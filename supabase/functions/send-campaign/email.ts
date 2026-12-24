// Branded campaign email. Pure (no network) so it can be rendered and tested on its own.
export const APP = "https://bettermefitness.app";
const IMG = "https://bxgukawnchpgbauiofmc.supabase.co/storage/v1/object/public/announcements/";
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));

export type Block = { k: string; t?: string; url?: string; img?: string };
export type Campaign = { subject: string; pub: string; slug: string; blocks: Block[] };

const FONT = "Inter,'Helvetica Neue',Arial,sans-serif";
const HEAD = "'Russo One',Impact,'Arial Black',Arial,sans-serif";
const okLink = (u?: string) => /^https:\/\/[^\s"'<>]+$/i.test(u ?? "");
const okImg = (u?: string) => !!u && u.startsWith(IMG) && /^[A-Za-z0-9._-]+$/.test(u.slice(IMG.length));
const row = (html: string, pad = "10px 32px") => `<tr><td class="px" style="padding:${pad};font-family:${FONT};text-align:center;">${html}</td></tr>`;

function block(b: Block): string {
  const t = (b.t ?? "").trim();
  if (b.k === "head") return t ? row(`<h1 style="margin:0;font-family:${HEAD};font-weight:400;font-size:28px;line-height:1.2;color:#FFFFFF;">${esc(t)}</h1>`) : "";
  if (b.k === "text") return t.split(/\n\s*\n/).filter((p) => p.trim()).map((p) => row(`<p style="margin:0;font-size:16px;line-height:1.55;color:#D3C8CB;">${esc(p.trim()).replace(/\n/g, "<br>")}</p>`, "7px 32px")).join("");
  if (b.k === "pic") return okImg(b.img) ? row(`<img src="${esc(b.img)}" width="536" alt="${esc(t)}" style="display:block;width:100%;height:auto;border:0;border-radius:14px;">${t ? `<p style="margin:8px 0 0;font-size:13px;line-height:1.4;color:#CDBFC3;">${esc(t)}</p>` : ""}`) : "";
  if (b.k === "btn") return t && okLink(b.url) ? row(`<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center"><tr><td align="center" bgcolor="#C92A30" style="background:#C92A30;border-radius:14px;"><a href="${esc(b.url)}" style="display:inline-block;padding:15px 32px;font-family:${FONT};font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">${esc(t)}</a></td></tr></table>`, "14px 32px") : "";
  return "";
}

export function render(c: Campaign, unsub: string): string {
  const web = c.pub !== "email" && c.slug ? row(`<a href="${APP}/news/?c=${esc(c.slug)}" style="font-size:14px;color:#CDBFC3;text-decoration:underline;">View and share as a web page</a>`, "10px 32px 0") : "";
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>${esc(c.subject)}</title>
<style>@media (max-width:480px){.px{padding-left:20px!important;padding-right:20px!important}}</style></head>
<body style="margin:0;padding:0;background:#150F14;-webkit-text-size-adjust:100%;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#150F14" style="background:#150F14;"><tr><td align="center" style="padding:20px 10px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" bgcolor="#150F14" background="${APP}/news/email-bg.jpg" style="width:100%;max-width:600px;background:#150F14 url('${APP}/news/email-bg.jpg') top center/600px auto no-repeat;border:1px solid #3A2A30;border-radius:20px;">
<tr><td align="center" style="padding:26px 24px 18px;border-bottom:1px solid #E6373C;"><img src="${APP}/logo.png" width="260" alt="BetterMe Fitness &amp; Performance" style="display:block;width:260px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td style="height:14px;line-height:14px;font-size:0;">&nbsp;</td></tr>
${c.blocks.map(block).join("\n")}
${web}
<tr><td style="height:18px;line-height:18px;font-size:0;">&nbsp;</td></tr>
<tr><td class="px" align="center" style="border-top:1px solid #3A2A30;padding:18px 24px;font-family:${FONT};font-size:12px;line-height:1.6;color:#ABABB0;">BetterMe Fitness &amp; Performance<br>15691 FM 423, Suite 300, Frisco, TX 75033<br>You got this email because you are a BetterMe member. <a href="${esc(unsub)}" style="color:#ABABB0;text-decoration:underline;">Unsubscribe</a></td></tr>
</table></td></tr></table></body></html>`;
}

export function plain(c: Campaign, unsub: string): string {
  const b = c.blocks.map((x) => x.k === "pic" ? "" : x.k === "btn" ? (okLink(x.url) && x.t ? `${x.t}: ${x.url}` : "") : (x.t ?? "").trim()).filter(Boolean).join("\n\n");
  return `${b}\n\nBetterMe Fitness & Performance\n15691 FM 423, Suite 300, Frisco, TX 75033\nUnsubscribe: ${unsub}\n`;
}
