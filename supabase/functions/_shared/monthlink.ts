// One-time payment links for a single month of Founder Membership (the member's recurring payments are separate and untouched).
// Pure code so it can be tested with Node. Only the SHA-256 of each private link token is kept here.
export type MonthLink = { key: string; user: string; name: string; cents: number; until: string; charge?: string };
export const LINKS: Record<string, MonthLink> = {
  '4b97351029fb26fc0ef7bcba36c2743aee2d39c626bf35e0fedce50650d22c6a': { key: 'founder-2026-12-27-a', user: 'c21283fd-88ce-4bda-9435-f444265fde01', name: 'Founder Membership, Dec 27 to Jan 27', cents: 12998, until: '2027-01-26',
    charge: '1217cc4ecbc123b589cc225b563f9aeeb92e3c97a7e8deba65934250c5be53ce' },
};

async function hash(token: string): Promise<string> {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token)));
  return [...h].map((b) => b.toString(16).padStart(2, '0')).join('');
}
export async function findLink(token: string): Promise<MonthLink | null> {
  return /^[A-Za-z0-9_-]{32}$/.test(token) ? LINKS[await hash(token)] ?? null : null;
}
// The separate private code that allows charging the member's saved card (never the code in the member's link).
export async function mayCharge(link: MonthLink, code: string): Promise<boolean> {
  return !!link.charge && /^[A-Za-z0-9_-]{32}$/.test(code) && await hash(code) === link.charge;
}

type Session = { id: string; status: string | null; payment_status: string; url: string | null; amount_total: number | null; metadata: Record<string, string> | null };
// This link's earlier checkouts: one that was paid, and one still open that can be used again (so two tabs can't pay twice).
export function sortSessions(all: Session[], key: string): { paid: Session | null; open: Session | null; count: number } {
  const mine = all.filter((s) => s.metadata?.month_link === key);
  return { paid: mine.find((s) => s.payment_status === 'paid') ?? null, open: mine.find((s) => s.status === 'open' && !!s.url) ?? null, count: mine.length };
}
