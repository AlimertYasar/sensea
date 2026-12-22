// Signing in and out, tying together the session, subscriptions and sync.
import { deleteAccount as deleteRemote, getAccount, logoutRemote, type AuthReply } from './api';
import { googleSignOut } from './auth/providers';
import { track } from './monitoring';
import { purchasesLogIn, purchasesLogOut } from './purchases';
import { clearSession, saveSession, updateAccount, useSession } from './session';
import { useStore } from './store';
import { clearTryon } from './tryonStore';
import { resetSync, syncNow } from './sync';

/** Re-read the account (name, sign-in methods, granted tier) and apply its tier. */
export async function refreshAccount() {
  try {
    await updateAccount(await getAccount());
  } catch {}
  const s = useStore.getState();
  s.setTier(s.tier);
}

export async function signedIn(reply: AuthReply, name?: string) {
  await saveSession(reply.token, reply.user);
  useStore.getState().setTier(useStore.getState().tier);
  // the welcome steps asked for a name; keep it if the account doesn't have one
  const p = useStore.getState().profile;
  if (!p.name && (reply.user.name || name)) useStore.getState().setProfile({ name: reply.user.name || name || '' });
  track(reply.created ? 'signup' : 'login');
  const s = useStore.getState();
  if (reply.created && s.entries.some((e) => e.trial)) track('trial_signup'); // the guest outfit led to an account
  s.setProfile({ trialDone: true });
  void purchasesLogIn(reply.user.id);
  void syncNow();
}

async function forgetHere() {
  await clearSession();
  await resetSync();
  await googleSignOut();
  await purchasesLogOut();
  useStore.getState().wipeAccountData();
  clearTryon();
  useSession.setState({ authMode: 'login', skippedWelcome: false });
}

export async function signOut() {
  await syncNow().catch(() => {}); // send any last changes first
  await logoutRemote().catch(() => {});
  await forgetHere();
}

export async function deleteMyAccount() {
  await deleteRemote();
  track('account_deleted');
  await forgetHere();
}
