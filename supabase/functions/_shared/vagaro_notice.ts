// Emails Coach Kwan that an imported Vagaro member set up recurring payments, so he can cancel their Vagaro billing.
// Uses the same Resend key and sender as the welcome email. No amounts or card details are included.
import { niceDay } from "./payment_notice.ts";
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));

export function vagaroNoticeHtml(name: string, email: string, firstCharge: string | null = null): string {
  const app = "https://bettermefitness.app";
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>Cancel Vagaro</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;"><img src="${app}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;text-align:center;">
<h1 style="margin:0 0 12px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-weight:400;font-size:24px;line-height:1.25;color:#FFFFFF;">Cancel ${esc(name)} on Vagaro</h1>
<p style="margin:0;font-size:16px;line-height:1.5;color:#ABABB0;"><b style="color:#FFFFFF;">${esc(name)}</b> (${esc(email)}) has entered payment information and set up recurring payments in the BetterMe app. Please cancel their Vagaro billing so they are not charged twice.${firstCharge ? ` Their first BetterMe charge is on <b style="color:#FFFFFF;">${esc(firstCharge)}</b>, so please cancel Vagaro before then.` : ""}</p></td></tr>
<tr><td align="center" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:0 32px 32px;"><table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${app}" style="display:inline-block;padding:16px 36px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">Open the app</a></td></tr></table></td></tr>
<tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:Inter,Arial,sans-serif;font-size:12px;color:#ABABB0;">BetterMe Fitness &amp; Performance</td></tr>
</table></td></tr></table></body></html>`;
}

/** Never throws: the member's plan is already saved, so an email problem must not make Stripe retry the payment. */
export async function sendVagaroNotice(name: string, email: string, firstChargeOn: string | null = null): Promise<boolean> {
  try {
    const key = Deno.env.get("RESEND_API_KEY");
    if (!key) { console.error("vagaro notice: RESEND_API_KEY missing"); return false; }
    const from = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
    const to = Deno.env.get("COACH_NOTICE_TO") ?? "kwan@bettermefitness.app";
    const who = (name || email).trim();
    const r = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({ from, to: [to], subject: `Cancel Vagaro for ${who}`, html: vagaroNoticeHtml(who, email, firstChargeOn ? niceDay(firstChargeOn) : null) }),
    });
    if (!r.ok) console.error("vagaro notice: Resend said", r.status, await r.text());
    return r.ok;
  } catch (e) { console.error("vagaro notice failed", e); return false; }
}
