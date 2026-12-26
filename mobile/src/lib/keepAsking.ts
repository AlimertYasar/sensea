// Asking again when the connection drops while the server is still drawing (the phone was locked, the network changed).
// The server recognises the key and hands over the answer it already has, so nothing is drawn or counted twice.

/** Names one request; the server only looks it up within the same account. */
export function requestKey(): string {
  let s = '';
  while (s.length < 24) s += Math.random().toString(36).slice(2);
  return s.slice(0, 24);
}

export async function keepAsking<T>(
  ask: (key: string) => Promise<T>,
  dropped: (e: unknown) => boolean,
  waits: number[] = [1500, 4000],
): Promise<T> {
  const key = requestKey();
  for (let n = 0; ; n++) {
    try {
      return await ask(key);
    } catch (e) {
      if (n >= waits.length || !dropped(e)) throw e;
      await new Promise((r) => setTimeout(r, waits[n]));
    }
  }
}
