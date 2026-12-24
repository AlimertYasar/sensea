// Signing in and out, tying together the session, subscriptions and sync.
import { DEV_TIER, deleteAccount as deleteRemote, getAccount, logoutRemote, type AuthReply } from './api';
import { googleSignOut } from './auth/providers';
import { track } from './monitoring';
import { purchasesAvailable, purchasesLogIn, purchasesLogOut } from './purchases';
import { clearSession, saveSession, updateAccount, useSession } from './session';
import { useStore } from './store';
import { clearTryon } from './tryonStore';
import { resetSync, syncNow, syncPhotosNow } from './sync';

/** Re-read the account (name, sign-in methods, granted tier) and apply its tier. */
export async function refreshAccount() {
  try {
    await updateAccount(await getAccount());
  } catch {}
  applyTier();
}

/** The cached plan may come from a gift or an invite reward that has ended: start from what the store says, not from it. */
function applyTier() {
  const { tier, storeTier, setTier } = useStore.getState();
  setTier(purchasesAvailable ? (storeTier ?? tier) : DEV_TIER || 'free');
}

export async function signedIn(reply: AuthReply, name?: string) {
  // a new account starts with the welcome steps (set first, so Bugün doesn't show for a moment)
  if (reply.created) useStore.getState().setProfile({ tasteDone: false });
  await saveSession(reply.token, reply.user);
  applyTier();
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
  await Promise.race([syncPhotosNow(), new Promise((r) => setTimeout(r, 15_000))]); // and the last pictures, if they get there in time
  await logoutRemote().catch(() => {});
  await forgetHere();
}

export async function deleteMyAccount() {
  await deleteRemote();
  track('account_deleted');
  await forgetHere();
}
