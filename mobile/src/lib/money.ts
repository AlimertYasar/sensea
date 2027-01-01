// Amounts worked out from a store price (no React Native imports, so `node --test` can read it).

/** `value` written the way the store wrote `priceString` ("1.699,00 TL", "₺1.699", "$3.99"); null when it holds no number. */
export function moneyLike(priceString: string, value: number, short = false): string | null {
  const number = /\d(?:[\d.,\s\u00a0\u202f’']*\d)?/.exec(priceString)?.[0];
  if (!number || !Number.isFinite(value)) return null;
  const mark = /([.,])\d{1,2}$/.exec(number)?.[1] ?? (/\./.test(number) || /TL|TRY|₺/.test(priceString) ? ',' : '.');
  const [whole, cents] = value.toFixed(2).split('.');
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, mark === ',' ? '.' : ',');
  return priceString.replace(number, () => (short && cents === '00' ? grouped : `${grouped}${mark}${cents}`));
}
