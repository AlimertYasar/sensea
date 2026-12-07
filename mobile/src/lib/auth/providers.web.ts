// Google and Apple sign-in on the website, with each provider's own browser script.
// Google: Google Identity Services (a pop-up that returns an ID token).
// Apple: Sign in with Apple JS (needs a Services ID set up for this domain in the Apple Developer account).

export const GOOGLE_WEB_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '';
const APPLE_SERVICE_ID = process.env.EXPO_PUBLIC_APPLE_SERVICE_ID ?? '';

export interface ProviderResult {
  idToken: string;
  nonce?: string;
  name?: string;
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
  await loadScript('https://accounts.google.com/gsi/client');
  const google = (window as any).google;
  // The OAuth pop-up flow ("implicit" id_token) works in Safari too, unlike One Tap.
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
      google?.accounts?.id?.initialize({
        client_id: GOOGLE_WEB_CLIENT_ID,
        nonce,
        callback: (r: { credential?: string }) => (r.credential ? resolve({ idToken: r.credential }) : resolve(null)),
      });
      google?.accounts?.id?.prompt();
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
    void reject;
  });
}

export async function googleSignOut() {}

export async function appleAvailable(): Promise<boolean> {
  return !!APPLE_SERVICE_ID;
}

export async function signInWithApple(): Promise<ProviderResult | null> {
  await loadScript('https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/en_US/appleid.auth.js');
  const AppleID = (window as any).AppleID;
  const nonce = randomNonce();
  AppleID.auth.init({
    clientId: APPLE_SERVICE_ID,
    scope: 'name email',
    redirectURI: `${window.location.origin}/`,
    usePopup: true,
    nonce: await sha256(nonce),
  });
  try {
    const res = await AppleID.auth.signIn();
    const token = res?.authorization?.id_token;
    if (!token) return null;
    return { idToken: token, nonce, name: res?.user?.name?.firstName };
  } catch (e: any) {
    if (e?.error === 'popup_closed_by_user' || e?.error === 'user_cancelled_authorize') return null;
    throw e;
  }
}
