// A browser has no lasting code of its own and the website makes none.
// EXPO_PUBLIC_FAKE_DEVICE=1 (local test builds only) lets a test stand in for a phone.
export async function deviceId(): Promise<string | null> {
  return process.env.EXPO_PUBLIC_FAKE_DEVICE === '1' ? localStorage.getItem('sensea.test.device') : null;
}
