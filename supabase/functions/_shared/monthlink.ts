// One-time payment links for a single month of Founder Membership (the member's recurring payments are separate and untouched).
// Pure code so it can be tested with Node. Only the SHA-256 of each private link token is kept here.
export type MonthLink = { key: string; user: string; name: string; until: string };
export const LINKS: Record<string, MonthLink> = {
  '4b97351029fb26fc0ef7bcba36c2743aee2d39c626bf35e0fedce50650d22c6a': { key: 'founder-2026-12-27-a', user: 'c21283fd-88ce-4bda-9435-f444265fde01', name: 'Founder Membership, Dec 27 to Jan 27', until: '2027-01-26' },
};

export async function findLink(token: string): Promise<MonthLink | null> {
  if (!/^[A-Za-z0-9_-]{32}$/.test(token)) return null;
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token)));
  return LINKS[[...h].map((b) => b.toString(16).padStart(2, '0')).join('')] ?? null;
}

export type Discount = { kind: string; pct: number | null; amount_cents: number | null; ends_on: string | null } | null;
// The monthly price less the member's own discount. Null when there is no sensible amount to charge.
export function monthCents(price: unknown, d: Discount, today: string): number | null {
  const full = Math.round(Number(price));
  if (!(full >= 100 && full <= 500000)) return null;
  let cents = full;
  if (d && (!d.ends_on || d.ends_on >= today)) cents -= d.kind === 'pct' ? Math.round(full * (d.pct || 0) / 100) : (d.amount_cents || 0);
  return cents >= 100 ? cents : null;
}

type Session = { id: string; status: string | null; payment_status: string; url: string | null; amount_total: number | null; metadata: Record<string, string> | null };
// This link's earlier checkouts: one that was paid, and one still open that can be used again (so two tabs can't pay twice).
export function sortSessions(all: Session[], key: string): { paid: Session | null; open: Session | null; count: number } {
  const mine = all.filter((s) => s.metadata?.month_link === key);
  return { paid: mine.find((s) => s.payment_status === 'paid') ?? null, open: mine.find((s) => s.status === 'open' && !!s.url) ?? null, count: mine.length };
}
