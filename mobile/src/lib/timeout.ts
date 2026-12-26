/** The promise's answer, or an error when it takes longer than `ms`. Pure (tests/timeout.test.mjs). */
export function within<T>(p: Promise<T>, ms: number): Promise<T> {
  return new Promise((ok, fail) => {
    const timer = setTimeout(() => fail(new Error('timeout')), ms);
    p.then(ok, fail).finally(() => clearTimeout(timer));
  });
}
