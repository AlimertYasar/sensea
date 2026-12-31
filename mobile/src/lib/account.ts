// Signing in and out, tying together the session, subscriptions and sync.
import { DEV_TIER, deleteAccount as deleteRemote, getAccount, logoutRemote, type AuthReply } from './api';
import { googleSignOut, type ProviderResult } from './auth/providers';
import { resetDiscover } from './discoverStore';
import { forgetDownload } from './exportData';
import { track } from './monitoring';
import { purchasesAvailable, purchasesLogIn, purchasesLogOut } from './purchases';
import { clearSession, forgetInvite, getToken, saveSession, updateAccount, useSession } from './session';
import { useStore } from './store';
import { clearTryon } from './tryonStore';
import { clearPictures } from './media';
import { within } from './timeout';
import { leaveOtherAccount, resetSync, syncNow, syncPhotosNow, unsentChanges } from './sync';

/** A slow connection doesn't keep anyone out: after this the app opens and the profile follows. */
const ARRIVE_MS = 8000;

/** Re-read the account (name, sign-in methods, granted tier) and apply its tier. */
export async function refreshAccount() {
  try {
    await updateAccount(await getAccount());
  } catch {}
  applyTier();
}

/** The cached plan may come from a gift or an earned month that has ended: start from what the store says, not from it. */
function applyTier() {
  const { tier, storeTier, setTier } = useStore.getState();
  setTier(purchasesAvailable ? (storeTier ?? tier) : DEV_TIER || 'free');
}

export async function signedIn(reply: AuthReply, name?: string) {
  await leaveOtherAccount(reply.user.id);
  // a new account starts with the welcome steps (set first, so Bugün doesn't show for a moment)
  if (reply.created) useStore.getState().setProfile({ tasteDone: false });
  // an existing account: the app opens once its profile is here, or it would start without a clothing section
  if (!reply.created) useSession.setState({ arriving: true });
  await saveSession(reply.token, reply.user);
  applyTier();
  // the welcome steps asked for a name; keep it if the account doesn't have one
  const p = useStore.getState().profile;
  if (!p.name && (reply.user.name || name)) useStore.getState().setProfile({ name: reply.user.name || name || '' });
  if (reply.created) void forgetInvite();
  track(reply.created ? 'signup' : 'login');
  const s = useStore.getState();
  if (reply.created && s.entries.some((e) => e.trial)) track('trial_signup'); // the guest outfit led to an account
  s.setProfile({ trialDone: true, guestAi: null }); // from here on the account's own answer about AI counts
  void purchasesLogIn(reply.user.id);
  void within(syncNow(), ARRIVE_MS).catch(() => {}).then(() => useSession.setState({ arriving: false }));
}

async function forgetHere() {
  // everything on this device first: the next person may sign in while the store and Google are still answering
  await clearSession();
  useStore.getState().wipeAccountData();
  clearPictures();
  forgetDownload();
  clearTryon();
  resetDiscover();
  await resetSync();
  await googleSignOut();
  await purchasesLogOut();
  useSession.setState({ authMode: 'login', skippedWelcome: false });
}

/** Signs out. `false`: some changes could not be sent and would be lost; nothing was done (unless `anyway`). */
export async function signOut(anyway = false): Promise<boolean> {
  await syncNow().catch(() => {}); // send any last changes first
  if (!anyway && getToken() && unsentChanges()) return false;
  await Promise.race([syncPhotosNow(), new Promise((r) => setTimeout(r, 15_000))]); // and the last pictures, if they get there in time
  await logoutRemote().catch(() => {});
  await forgetHere();
  return true;
}

/** `apple`: the sign-in repeated just now. Returns whether Apple's link to Sensea is gone as well. */
export async function deleteMyAccount(apple?: ProviderResult | null): Promise<boolean> {
  const r = await deleteRemote(apple?.code ? { apple_token: apple.idToken, apple_nonce: apple.nonce, apple_code: apple.code } : undefined);
  track('account_deleted');
  await forgetHere();
  return r?.apple_ended === true;
}
