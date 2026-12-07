
/**
 * Tool-call markup a model sometimes leaks into text ('… </why> <parameter name="tip">…').
 * Returns the clean "why" and, if the tip was stuck inside it, that tip.
 */
export function splitLeak(why: string, tip?: string): { why: string; tip: string } {
  const clean = (s: string) =>
    s
      .replace(/<\/?\s*(?:parameter|why|tip|invoke)\b[^>]*>?/gi, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  const m = why.match(/<\/\s*why\s*>|<\s*parameter[^>]*name=["']?tip/i);
  if (!m || m.index == null) return { why: clean(why), tip: clean(tip ?? '') };
  const rest = why.slice(m.index + m[0].length).replace(/^[^<>]{0,30}>/, '');
  return { why: clean(why.slice(0, m.index)), tip: clean(tip ?? '') || clean(rest) };
}
