import { useEffect, useState } from 'react';

import type { Proof } from '../api';
import type { Account } from '../session';
import { appleAvailable, googleAvailable, signInWithApple, signInWithGoogle } from './providers';

type Provider = 'apple' | 'google';

/** The sign-ins of this account that can be repeated on this device, to show who is asking. */
export function useProveWith(account: Account | null): Provider[] {
  const [apple, setApple] = useState(false);
  useEffect(() => {
    void appleAvailable().then(setApple);
  }, []);
  return (['apple', 'google'] as const).filter((p) => account?.providers.includes(p) && (p === 'apple' ? apple : googleAvailable()));
}

/** Signs in once more. null: the person closed the window. Call it straight from the tap (Safari blocks the window otherwise). */
export async function proveWith(provider: Provider): Promise<Extract<Proof, { provider: string }> | null> {
  const r = await (provider === 'google' ? signInWithGoogle() : signInWithApple());
  return r && { provider, id_token: r.idToken, nonce: r.nonce };
}
