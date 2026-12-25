// How a measured ratio to its limit is written wherever the site shows one: a violation never rounds to the limit.
import { formatNumber } from '@fasl-work/caos-app-shell';

/** A ratio to a limit of one, to three digits, or to as many as it takes for a value above the limit to print above it. */
export function limitText(v: number, lang: 'en' | 'es'): string {
  const at = (digits: number) => formatNumber(v, lang, { digits });
  if (v <= 1) return at(3);
  const one = formatNumber(1, lang, { digits: 3 });
  let digits = 3;
  while (digits < 17 && at(digits) === one) digits += 1;
  return at(digits);
}
