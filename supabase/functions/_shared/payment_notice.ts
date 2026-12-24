// Payment emails: one to Coach Kwan (with the amount) and one confirmation to the member.
// Same Resend key and sender as the welcome email. Never throws: the plan is already saved,
// so an email problem must not make Stripe retry the payment.
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const APP = "https://bettermefitness.app";

export const money = (cents: number) => "$" + (cents / 100).toLocaleString("en-US", { minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2 });

export type Pay = { memberName: string; memberEmail: string; plan: string; cents: number; kind: "new" | "renewal" | "challenge"; firstChargeOn?: string | null; newAccount?: boolean };

// "2026-12-29" -> "Dec 29, 2026". Built from the parts so no time zone can shift the day.
export function niceDay(ymd: string): string {
  const [y, m, d] = ymd.split("-").map(Number);
  return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1] + " " + d + ", " + y;
}
// Card saved but nothing charged yet (the first charge is on a later date).
export const setupOnly = (x: Pay) => x.cents === 0 && !!x.firstChargeOn;

function shell(title: string, bodyHtml: string, button: string): string {
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>${esc(title)}</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;"><img src="${APP}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px 24px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;text-align:center;">
<h1 style="margin:0 0 12px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-weight:400;font-size:24px;line-height:1.25;color:#FFFFFF;">${esc(title)}</h1>${bodyHtml}</td></tr>
<tr><td align="center" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:0 24px 32px;"><table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}" style="display:inline-block;padding:16px 36px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">${esc(button)}</a></td></tr></table></td></tr>
<tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:Inter,Arial,sans-serif;font-size:12px;color:#ABABB0;">BetterMe Fitness &amp; Performance</td></tr>
</table></td></tr></table></body></html>`;
}
const p = (s: string) => `<p style="margin:0 0 8px;font-size:16px;line-height:1.5;color:#ABABB0;word-break:break-word;">${s}</p>`;
const row = (a: string, b: string) => `<tr><td style="padding:10px 0;border-top:1px solid #2A2A2E;font-size:14px;color:#ABABB0;text-align:left;">${a}</td><td style="padding:10px 0;border-top:1px solid #2A2A2E;font-size:15px;color:#FFFFFF;font-weight:700;text-align:right;word-break:break-word;">${b}</td></tr>`;

export function coachHtml(x: Pay): string {
  if (setupOnly(x)) {
    const r = row("Member", esc(x.memberName || x.memberEmail)) + row("Email", esc(x.memberEmail)) + row("For", esc(x.plan)) + row("First charge", esc(niceDay(x.firstChargeOn!)));
    return shell("Payment method set up", p("No charge yet. Their card is saved securely with Stripe.") + `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 0;">${r}</table>`, "Open the app");
  }
  const what = x.kind === "renewal" ? "Membership renewal" : x.kind === "challenge" ? "Challenge entry" : "New payment";
  const rows = row("Member", esc(x.memberName || x.memberEmail)) + row("Email", esc(x.memberEmail)) + row("For", esc(x.plan)) + row("Amount", esc(money(x.cents)));
  return shell("Payment received", p(esc(what) + " in the BetterMe app.") + `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 0;">${rows}</table>`, "Open the app");
}
export function memberHtml(x: Pay): string {
  const first = (x.memberName || "").trim().split(/\s+/)[0];
  if (setupOnly(x)) {
    const r = row("For", esc(x.plan)) + row("First charge", esc(niceDay(x.firstChargeOn!)));
    return shell("Payment method saved", p(first ? "Hi " + esc(first) + "," : "Hi,") + p("Your card is saved securely with Stripe and you're all set. You won't be charged until " + esc(niceDay(x.firstChargeOn!)) + ".") + `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 0;">${r}</table>`, "Open BetterMe");
  }
  const line = x.kind === "renewal" ? "Your membership payment went through. Thank you!" : x.kind === "challenge" ? "You're in! Your challenge entry is confirmed." : "Your payment went through and you're all set.";
  const rows = row("For", esc(x.plan)) + row("Amount", esc(money(x.cents)));
  const acct = x.newAccount ? p("We set up your BetterMe account with <b style=\"color:#FFFFFF;\">" + esc(x.memberEmail) + "</b>. Open the app and sign in with that email. We send you a 6-digit code, no password. Then sign the waiver and you can book your first class.") : "";
  return shell("Payment confirmed", p(first ? "Hi " + esc(first) + "," : "Hi,") + p(line) + acct + `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 0;">${rows}</table>`, "Open BetterMe");
}

async function send(to: string, subject: string, html: string): Promise<boolean> {
  const key = Deno.env.get("RESEND_API_KEY");
  if (!key) { console.error("payment notice: RESEND_API_KEY missing"); return false; }
  const from = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
  const r = await fetch("https://api.resend.com/emails", { method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body: JSON.stringify({ from, to: [to], subject, html }) });
  if (!r.ok) console.error("payment notice: Resend said", r.status, await r.text());
  return r.ok;
}

// Tells Coach Kwan something needs a person: e.g. a visitor paid but their account could not be created. Never throws.
export async function sendCoachProblem(subject: string, lines: string[]): Promise<void> {
  try {
    const coach = Deno.env.get("COACH_NOTICE_TO") ?? "kwan@bettermefitness.app";
    await send(coach, subject, shell(subject, lines.map((l) => p(esc(l))).join(""), "Open the app"));
  } catch (e) { console.error("coach problem email failed", e); }
}

export async function sendPaymentEmails(x: Pay): Promise<void> {
  try {
    const coach = Deno.env.get("COACH_NOTICE_TO") ?? "kwan@bettermefitness.app";
    const who = (x.memberName || x.memberEmail).trim();
    const setup = setupOnly(x);
    await send(coach, (setup ? "Payment method set up: " : "Payment received: ") + who, coachHtml(x)).catch((e) => console.error("coach payment email", e));
    if (x.memberEmail) await send(x.memberEmail, (setup ? "Payment method saved: " : "Payment confirmed: ") + x.plan, memberHtml(x)).catch((e) => console.error("member payment email", e));
  } catch (e) { console.error("payment notice failed", e); }
}
