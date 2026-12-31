// Google and Apple sign-in on the website, with each provider's own browser script.
// Google: Google Identity Services (a pop-up that returns an ID token).
// Apple: Sign in with Apple JS (needs a Services ID set up for this domain in the Apple Developer account).
// Both send people back to the address the site was opened at, so sensea.style and the old sensea-web.onrender.com
// work side by side as long as each is registered at Google and at Apple.

export const GOOGLE_WEB_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '';
// a public id, not a secret; the API accepts the same one (accounts.APPLE_WEB_SERVICE_ID)
const APPLE_SERVICE_ID = process.env.EXPO_PUBLIC_APPLE_SERVICE_ID || 'com.alimertyasar.sensea.web';

export interface ProviderResult {
  idToken: string;
  nonce?: string;
  name?: string;
  code?: string;
}

const scripts: Record<string, Promise<void>> = {};
function loadScript(src: string): Promise<void> {
  scripts[src] ??= new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => {
      delete scripts[src];
      reject(new Error('script'));
    };
    document.head.appendChild(s);
  });
  return scripts[src];
}

function randomNonce() {
  const a = new Uint8Array(16);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, '0')).join('');
}

async function sha256(text: string) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
}

export function googleAvailable(): boolean {
  return !!GOOGLE_WEB_CLIENT_ID;
}

export async function signInWithGoogle(): Promise<ProviderResult | null> {
  // The window opens straight from the tap: after a download Safari would block it. The OAuth
  // pop-up flow ("implicit" id_token) works in Safari too, unlike One Tap.
  return new Promise((resolve, reject) => {
    const nonce = randomNonce();
    const params = new URLSearchParams({
      client_id: GOOGLE_WEB_CLIENT_ID,
      response_type: 'id_token',
      scope: 'openid email profile',
      redirect_uri: `${window.location.origin}/auth-callback.html`,
      nonce,
      prompt: 'select_account',
    });
    const w = 480;
    const h = 640;
    const popup = window.open(
      `https://accounts.google.com/o/oauth2/v2/auth?${params}`,
      'google-signin',
      `width=${w},height=${h},left=${(screen.width - w) / 2},top=${(screen.height - h) / 2}`,
    );
    if (!popup) {
      // pop-up blocked: fall back to Google's own button prompt
      loadScript('https://accounts.google.com/gsi/client')
        .then(() => {
          const id = (window as any).google.accounts.id;
          id.initialize({
            client_id: GOOGLE_WEB_CLIENT_ID,
            nonce,
            callback: (r: { credential?: string }) => resolve(r.credential ? { idToken: r.credential } : null),
          });
          // closed or not shown: the sign-in screen must not wait for it forever
          id.prompt((m: any) => {
            if (m?.isSkippedMoment?.() || (m?.isDismissedMoment?.() && m.getDismissedReason?.() !== 'credential_returned')) resolve(null);
          });
        })
        .catch(reject);
      return;
    }
    const onMessage = (ev: MessageEvent) => {
      if (ev.origin !== window.location.origin || ev.data?.source !== 'sensea-auth') return;
      cleanup();
      const token = new URLSearchParams(String(ev.data.hash || '').replace(/^#/, '')).get('id_token');
      resolve(token ? { idToken: token } : null);
    };
    const timer = setInterval(() => {
      if (popup.closed) {
        cleanup();
        resolve(null);
      }
    }, 600);
    const cleanup = () => {
      clearInterval(timer);
      window.removeEventListener('message', onMessage);
    };
    window.addEventListener('message', onMessage);
  });
}

export async function googleSignOut() {}

let appleReady: string | null = null; // the nonce Apple's script was set up with; good for one sign-in
let applePreparing: Promise<void> | null = null;

/** Loads and sets up Apple's script. Done before the button is pressed: Safari blocks the pop-up unless it opens
 *  straight from the tap, so nothing may be downloaded in between. */
function prepareApple(): Promise<void> {
  applePreparing ??= (async () => {
    try {
      await loadScript('https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/en_US/appleid.auth.js');
      const nonce = randomNonce();
      (window as any).AppleID.auth.init({
        clientId: APPLE_SERVICE_ID,
        scope: 'name email',
        redirectURI: `${window.location.origin}/`,
        usePopup: true,
        nonce: await sha256(nonce),
      });
      appleReady = nonce;
    } finally {
      applePreparing = null;
    }
  })();
  return applePreparing;
}

export async function appleAvailable(): Promise<boolean> {
  if (!appleReady) prepareApple().catch(() => {}); // no connection yet: tried again when the button is pressed
  return true;
}

export async function signInWithApple(): Promise<ProviderResult | null> {
  if (!appleReady) await prepareApple();
  const nonce = appleReady!;
  appleReady = null;
  try {
    const res = await (window as any).AppleID.auth.signIn();
    const token = res?.authorization?.id_token;
    if (!token) return null;
    return { idToken: token, nonce, name: res?.user?.name?.firstName, code: res.authorization.code };
  } catch (e: any) {
    if (e?.error === 'popup_closed_by_user' || e?.error === 'user_cancelled_authorize') return null;
    throw e;
  } finally {
    prepareApple().catch(() => {}); // a fresh nonce for the next try
  }
}
