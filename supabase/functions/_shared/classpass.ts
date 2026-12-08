// Reads a ClassPass booking or cancellation email. Pure functions, no network, so they can be tested alone (tests/classpass_parse_test.mjs).
// ClassPass writes to the studio from noreply@info.classpass.com. Subjects (from other studios' systems that read the same mail):
//   "ClassPass user reservation" = booking, "ClassPass reservation canceled by user" = cancellation, "ClassPass Daily Roster" = roster.
// The body layout is NOT documented anywhere public, so the parser finds each field by its label, not its position, and anything
// it cannot read goes to the coach's "needs a look" list instead of being guessed. Check it against a real email before launch.

export type Kind = "booking" | "cancel" | "roster" | "other";
export interface Parsed {
  kind: Kind;
  reservation: string | null;
  className: string | null;
  location: string | null;
  localStart: string | null; // "YYYY-MM-DDTHH:MM" in the studio's own clock (Central); the database turns it into a real time
  name: string | null;
  email: string | null;
}

const SENDER = "noreply@info.classpass.com";
export const fromClassPass = (from: string, text: string): boolean =>
  from.toLowerCase().includes(SENDER) || new RegExp("from:[^\\n]*" + SENDER.replace(/\./g, "\\."), "i").test(text);

export function classify(subject: string): Kind {
  const s = subject.replace(/^\s*((fwd?|fw|re)\s*:\s*)+/i, "").trim().toLowerCase();
  if (/reservation (was )?cancel(l)?ed|cancel(l)?ation/.test(s) && s.includes("classpass")) return "cancel";
  if (s.includes("classpass") && /(user )?reservation/.test(s)) return "booking";
  if (s.includes("daily roster")) return "roster";
  return "other";
}

const decode = (s: string) =>
  s.replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#0?39;/g, "'")
    .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n));

/** HTML or plain text -> plain text, one line per block, so labels and values can be found line by line */
export function toText(body: string): string {
  let t = body;
  if (/<\/?(html|body|div|p|br|table|tr|td|span)\b/i.test(t)) {
    t = t.replace(/<(style|script)[\s\S]*?<\/\1>/gi, "").replace(/<(br|\/p|\/div|\/tr|\/h\d|\/li)\s*\/?>/gi, "\n").replace(/<\/t[dh]>/gi, "\n").replace(/<[^>]+>/g, "");
  }
  return decode(t).replace(/\r/g, "").split("\n").map((l) => l.replace(/[ \t ]+/g, " ").trim()).filter((l) => l).join("\n");
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** value of the first matching label: "Label: value", or "Label" alone on a line with the value on the next line */
export function field(text: string, labels: string[]): string | null {
  const lines = text.split("\n");
  for (const label of labels) {
    const re = new RegExp("^" + esc(label) + "\\s*(?:[:\\-]\\s*(.*))?$", "i");
    for (let i = 0; i < lines.length; i++) {
      const m = lines[i].match(re);
      if (!m) continue;
      const rest = (m[1] ?? "").trim();
      if (rest) return rest;
      const next = lines[i + 1];
      if (next && !/^[A-Za-z][A-Za-z /]{1,30}:\s*$/.test(next)) return next.trim();
    }
  }
  return null;
}

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const pad = (n: number) => String(n).padStart(2, "0");

/** "Tuesday, December 10, 2026 at 6:00 AM", "Dec 10 2026 6:00am", "12/10/2026 6:00 PM", "2026-12-10 18:00" -> "2026-12-10T06:00" */
export function parseWhen(s: string, nowYear = new Date().getUTCFullYear()): string | null {
  const x = s.replace(/\bat\b/gi, " ").replace(/,/g, " ").replace(/\s+/g, " ").trim();
  let y: number, mo: number, d: number;
  let m = x.match(/(\d{4})-(\d{1,2})-(\d{1,2})/);
  if (m) { y = +m[1]; mo = +m[2]; d = +m[3]; }
  else if ((m = x.match(/\b(\d{1,2})\/(\d{1,2})\/(\d{2,4})\b/))) { mo = +m[1]; d = +m[2]; y = +m[3] < 100 ? 2000 + +m[3] : +m[3]; }
  else if ((m = x.match(/\b([A-Za-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?(?: (\d{4}))?\b/))) {
    mo = MONTHS.indexOf(m[1].slice(0, 3).toLowerCase()) + 1; d = +m[2]; y = m[3] ? +m[3] : nowYear;
    if (mo < 1) return null;
  } else if ((m = x.match(/\b(\d{1,2}) ([A-Za-z]{3,9})\.?(?: (\d{4}))?\b/))) {
    mo = MONTHS.indexOf(m[2].slice(0, 3).toLowerCase()) + 1; d = +m[1]; y = m[3] ? +m[3] : nowYear;
    if (mo < 1) return null;
  } else return null;
  const rest = x.replace(m![0], " ");
  const t = rest.match(/(\d{1,2}):(\d{2})\s*([ap])\.?m?\.?/i) ?? rest.match(/\b(\d{1,2})\s*([ap])\.?m\.?\b/i) ?? rest.match(/\b(\d{1,2}):(\d{2})\b/);
  if (!t) return null;
  let h: number, mi: number;
  if (t.length === 4 && /[ap]/i.test(t[3])) { h = +t[1]; mi = +t[2]; const pm = t[3].toLowerCase() === "p"; h = (h % 12) + (pm ? 12 : 0); }
  else if (t.length === 3 && /[ap]/i.test(t[2])) { h = +t[1]; mi = 0; const pm = t[2].toLowerCase() === "p"; h = (h % 12) + (pm ? 12 : 0); }
  else { h = +t[1]; mi = +t[2]; }
  if (mo > 12 || d > 31 || h > 23 || mi > 59) return null;
  return `${y}-${pad(mo)}-${pad(d)}T${pad(h)}:${pad(mi)}`;
}

const MAIL = /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i;
const OWN = /(@|\.)(classpass\.com|bettermefitness\.app)$/i;

export function parse(subject: string, body: string): Parsed {
  const kind = classify(subject);
  const text = toText(body);
  const out: Parsed = { kind, reservation: null, className: null, location: null, localStart: null, name: null, email: null };
  if (kind !== "booking" && kind !== "cancel") return out;

  const rid = text.match(/Reservation\s*(?:ID|key|number|#)\s*[:\-]?\s*\n?\s*([0-9a-f]{8,64})\b/i) ?? text.match(/\b([0-9a-f]{32})\b/i);
  out.reservation = rid ? rid[1].toLowerCase() : null;
  out.className = field(text, ["Class name", "Class", "Activity", "Service"]);
  out.location = field(text, ["Location", "Venue", "Studio"]);

  const when = field(text, ["Date and time", "Date & time", "Class time", "Start time", "When"]);
  const date = field(text, ["Date", "Class date"]), time = field(text, ["Time", "Start"]);
  out.localStart = (when && parseWhen(when)) || (date && time && parseWhen(date + " " + time)) || (date && parseWhen(date)) || null;

  // member: look inside the member section if there is one, else the whole text
  const mi = text.search(/^(Member information|Reservation made by|Member)\b/im);
  const section = mi >= 0 ? text.slice(mi) : text;
  const nm = field(section, ["Member name", "Name", "Reservation made by", "Member information", "Member"]);
  out.name = nm && !MAIL.test(nm) ? nm.replace(/\s+/g, " ").slice(0, 80) : nm ? nm.replace(MAIL, "").trim() || null : null;
  const em = field(section, ["Member email", "Email", "E-mail"]);
  const emails = [...(em ? [em] : []), ...section.split("\n")].flatMap((l) => l.match(new RegExp(MAIL.source, "gi")) ?? []).filter((e) => !OWN.test(e));
  out.email = emails.length ? emails[0].toLowerCase() : null;
  if (out.name && out.name.length < 2) out.name = null;
  return out;
}
