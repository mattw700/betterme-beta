// Marketing follow-up email for guests. Pure (no network) so it can be rendered and tested on its own.
export const APP = "https://bettermefitness.app";
export const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));

export type Prices = Record<string, number>;   // cents, from business_settings.prices
export const DEFAULTS: Prices = { founder: 9900, trial: 1999, dropin: 1000, pack8: 7000, pack12: 9500 };
export const money = (c: number) => { const d = c / 100; return "$" + (Number.isInteger(d) ? String(d) : d.toFixed(2)); };

export function render(first: string, className: string, prices: Prices, founderOff: number, optoutLink: string, nudge = false): string {
  const p = (k: string) => (prices[k] != null ? prices[k] : DEFAULTS[k]);
  const perClass = (k: string, n: number) => money(Math.round(p(k) / n));
  const FONT = "Inter,'Helvetica Neue',Arial,sans-serif";
  const HEAD = "'Russo One',Impact,'Arial Black',Arial,sans-serif";
  const row = (name: string, price: string, note: string) =>
    `<tr><td style="padding:12px 0;border-top:1px solid #2A2A2E;font-family:${FONT};font-size:15px;line-height:1.4;color:#FFFFFF;text-align:left;"><b>${esc(name)}</b><br><span style="font-size:13px;color:#ABABB0;">${esc(note)}</span></td><td align="right" valign="top" style="padding:12px 0;border-top:1px solid #2A2A2E;font-family:${FONT};font-size:16px;font-weight:700;color:#FFFFFF;white-space:nowrap;">${esc(price)}</td></tr>`;
  const save = p("dropin") > 0 ? Math.max(0, Math.floor((1 - p("founder") / (p("dropin") * 20)) * 100)) : 0;
  const perks = [
    "Unlimited classes, Monday to Friday",
    "1 free guest pass every month, bring a friend",
    founderOff > 0 ? `${founderOff}% off every challenge entry` : "",
  ].filter(Boolean).map((t) => `<tr><td width="24" valign="top" style="padding:4px 0;font-family:${FONT};font-size:15px;color:#E6373C;">&#10003;</td><td style="padding:4px 0;font-family:${FONT};font-size:15px;line-height:1.45;color:#FFFFFF;text-align:left;">${esc(t)}</td></tr>`).join("");
  const btn = (label: string) => `<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}" style="display:inline-block;padding:16px 36px;font-family:${FONT};font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">${esc(label)}</a></td></tr></table>`;
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>${nudge ? "Ready for your next class?" : "Thanks for training with us"}</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">${nudge ? "Your next class is on us to plan. Here is how to join BetterMe." : `Thanks for coming to ${esc(className)}. Here is how to join BetterMe.`}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;"><img src="${APP}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px 28px 8px;font-family:${FONT};color:#FFFFFF;text-align:center;">
<h1 style="margin:0 0 12px;font-family:${HEAD};font-weight:400;font-size:26px;line-height:1.2;color:#FFFFFF;">${nudge ? "Ready for your next class" : "Thanks for training with us"}${first ? ", " + esc(first) : ""}${nudge ? "?" : "!"}</h1>
<p style="margin:0;font-size:16px;line-height:1.5;color:#ABABB0;">${nudge ? `It has been a couple of weeks since you trained with us at <b style="color:#FFFFFF;">${esc(className)}</b>. Coach Kwan and the crew would love to see you back. Here is how to join.` : `We loved having you at <b style="color:#FFFFFF;">${esc(className)}</b>. If you felt the work, imagine a few weeks of it. Here is how to keep going with Coach Kwan and the BetterMe crew.`}</p></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:24px 28px 8px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#1B1012" style="background:#1B1012;border:1px solid #E6373C;border-radius:16px;"><tr><td style="padding:20px;font-family:${FONT};text-align:left;">
<span style="display:inline-block;background:#E6373C;color:#FFFFFF;font-size:12px;font-weight:700;letter-spacing:.04em;padding:4px 10px;border-radius:999px;">BEST VALUE</span>
<div style="font-family:${HEAD};font-size:22px;color:#FFFFFF;margin:10px 0 2px;">Founder Membership</div>
<div style="font-size:15px;color:#FFFFFF;margin-bottom:10px;"><span style="font-family:${HEAD};font-size:34px;">${esc(money(p("founder")))}</span> <span style="color:#ABABB0;">/ month</span></div>
<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">${perks}</table>
${save > 0 ? `<p style="margin:12px 0 0;font-size:13px;line-height:1.45;color:#ABABB0;">Up to ${save}% less per class than drop-in if you train every weekday.</p>` : ""}
</td></tr></table></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:20px 28px 8px;">
<div style="font-family:${FONT};font-size:13px;font-weight:700;letter-spacing:.06em;color:#ABABB0;text-align:left;margin-bottom:4px;">OTHER WAYS TO TRAIN</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
${row("5 Day Intro Trial", money(p("trial")), "5 consecutive days of workouts. Once per person.")}
${row("8 Class Package", money(p("pack8")), `8 classes, about ${perClass("pack8", 8)} each. Valid one month.`)}
${row("12 Class Package", money(p("pack12")), `12 classes, about ${perClass("pack12", 12)} each. Valid one month.`)}
${row("Drop-in Class", money(p("dropin")), "1 class, no commitment")}
</table></td></tr>
<tr><td align="center" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:24px 28px 28px;">
${btn("Join BetterMe")}
<p style="margin:16px 0 0;font-family:${FONT};font-size:14px;line-height:1.5;color:#ABABB0;">Sign in at bettermefitness.app with your email, pick a plan and book your next class. Questions? Just reply to this email.</p></td></tr>
<tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:${FONT};font-size:12px;line-height:1.6;color:#ABABB0;">BetterMe Fitness &amp; Performance<br>15691 FM 423, Suite 300, Frisco, TX 75033<br>${nudge ? "This is the last email we will send you about this." : "You got this email because you recently came to a BetterMe class as a guest."} <a href="${esc(optoutLink)}" style="color:#ABABB0;text-decoration:underline;">Unsubscribe</a></td></tr>
</table></td></tr></table></body></html>`;
}
