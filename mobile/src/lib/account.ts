// Signing in and out, tying together the session, subscriptions and sync.
import { deleteAccount as deleteRemote, logoutRemote, type AuthReply } from './api';
import { googleSignOut } from './auth/providers';
import { track } from './monitoring';
import { purchasesLogIn, purchasesLogOut } from './purchases';
import { clearSession, saveSession, useSession } from './session';
import { useStore } from './store';
import { resetSync, syncNow } from './sync';

export async function signedIn(reply: AuthReply, name?: string) {
  await saveSession(reply.token, reply.user);
  // the welcome steps asked for a name; keep it if the account doesn't have one
  const p = useStore.getState().profile;
  if (!p.name && (reply.user.name || name)) useStore.getState().setProfile({ name: reply.user.name || name || '' });
  track(reply.created ? 'signup' : 'login');
  void purchasesLogIn(reply.user.id);
  void syncNow();
}

async function forgetHere() {
  await clearSession();
  await resetSync();
  await googleSignOut();
  await purchasesLogOut();
  useStore.getState().wipeAccountData();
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
