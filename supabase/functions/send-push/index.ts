// Sends a phone notification for each new row in public.notices. Called by a database trigger, not by the app.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";
import { reminderEmail, signToken } from "../_shared/paylink.ts";

const TITLES: Record<string, string> = {
  book: "New booking",
  cancel: "Class cancelled",
  coachcancel: "Class cancelled",
  classmove: "Class time changed",
  msg: "Coach Kwan",
  sale: "New sale",
  vagaro: "Cancel Vagaro",
  chal: "Challenge",
  class: "New class added",
  classes: "New classes added",
  due: "Payment due",
  plan: "Added to your account",
  planbuy: "Added to your account",
  dueplan: "Payment needed",
  share: "Shared classes",
  test: "Test notification",
  bookconf: "Booking confirmed",
  remind: "Class reminder",
  checkin: "Check in for class",
  checkinrecap: "Class check-ins",
  low: "Low on classes",
  renew: "Membership renewal",
  payremind: "Payment due",
};

webpush.setVapidDetails("https://bettermefitness.app", Deno.env.get("VAPID_PUBLIC_KEY")!, Deno.env.get("VAPID_PRIVATE_KEY")!);
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

// ---- email copy of the alert (kinds below). Skips when no Resend key. Never throws. ----
const EMAIL_KINDS: Record<string, string> = { plan: "Added to your account", dueplan: "Payment needed to start booking", due: "Payment due", share: "Classes shared with you" };
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const APP = "https://bettermefitness.app";
function emailHtml(first: string, title: string, body: string, button: string): string {
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>${esc(title)}</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;"><img src="${APP}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px 24px 8px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;">
<h1 style="margin:0 0 12px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-weight:400;font-size:24px;line-height:1.25;color:#FFFFFF;">${esc(title)}</h1>
<p style="margin:0 0 8px;font-size:16px;line-height:1.5;color:#ABABB0;">${first ? "Hi " + esc(first) + "," : "Hi,"}</p>
<p style="margin:0;font-size:16px;line-height:1.5;color:#ABABB0;word-break:break-word;">${esc(body)}</p></td></tr>
<tr><td align="center" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:24px 24px 32px;"><table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}/" style="display:inline-block;padding:16px 36px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">${esc(button)}</a></td></tr></table></td></tr>
<tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:Inter,Arial,sans-serif;font-size:12px;color:#ABABB0;">BetterMe Fitness &amp; Performance</td></tr>
</table></td></tr></table></body></html>`;
}
// Founder payment reminder: its own design, with a private one-tap checkout link (see pay-link).
async function emailPayReminder(to_user: string): Promise<void> {
  try {
    const key = Deno.env.get("RESEND_API_KEY");
    if (!key) return;
    const [{ data: pr }, { data: rows }] = await Promise.all([
      db.from("profiles").select("name,email,role").eq("id", to_user).maybeSingle(),
      db.from("plans").select("ends_on,billing,stripe_subscription_id").eq("user_id", to_user).eq("plan_id", "founder"),
    ]);
    if (!pr?.email || pr.role !== "client") return;
    if ((rows ?? []).some((r) => r.stripe_subscription_id)) return; // already saved a card
    const end = (rows ?? []).filter((r) => r.billing === "manual").map((r) => r.ends_on as string).sort().pop();
    if (!end) return;
    const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago" }).format(new Date());
    const link = `${APP}/pay/#t=${await signToken(to_user, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!)}`;
    const mail = reminderEmail({ first: (pr.name ?? "").trim().split(/\s+/)[0], today, end, link, site: APP });
    const from = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
    const r = await fetch("https://api.resend.com/emails", { method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body: JSON.stringify({ from, to: [pr.email], reply_to: Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app", ...mail }) });
    if (!r.ok) console.error("pay reminder: Resend said", r.status, await r.text());
    else console.log("pay reminder sent", to_user, (await r.json()).id);
  } catch (e) { console.error("pay reminder failed", e); }
}

async function emailNotice(to_user: string, kind: string, body: string): Promise<void> {
  try {
    const subj = EMAIL_KINDS[kind];
    const key = Deno.env.get("RESEND_API_KEY");
    if (!subj || !key) return;
    const { data: pr } = await db.from("profiles").select("name,email,role").eq("id", to_user).maybeSingle();
    if (!pr?.email || pr.role !== "client") return;
    const needsPay = kind === "dueplan" || kind === "due";
    const from = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
    const r = await fetch("https://api.resend.com/emails", { method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body: JSON.stringify({ from, to: [pr.email], reply_to: Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app", subject: subj, html: emailHtml((pr.name ?? "").trim().split(/\s+/)[0], subj, body, needsPay ? "Open the app to pay" : "Open the app") }) });
    if (!r.ok) console.error("notice email: Resend said", r.status, await r.text());
  } catch (e) { console.error("notice email failed", e); }
}

Deno.serve(async (req) => {
  if (req.headers.get("x-push-secret") !== Deno.env.get("PUSH_WEBHOOK_SECRET")) return new Response("unauthorized", { status: 401 });
  let n: { id?: string; to_user?: string; kind?: string; body?: string };
  try { n = await req.json(); } catch { return new Response("bad request", { status: 400 }); }
  if (!n.to_user || !n.body) return new Response("nothing to send", { status: 200 });

  if (n.kind === "payremind") await emailPayReminder(n.to_user);
  else await emailNotice(n.to_user, n.kind ?? "", n.body);

  const { data: subs, error } = await db.from("push_subscriptions").select("id, endpoint, p256dh, auth").eq("user_id", n.to_user);
  if (error) return new Response("lookup failed", { status: 500 });
  if (!subs || !subs.length) return new Response("no devices", { status: 200 });

  const payload = JSON.stringify({ title: TITLES[n.kind ?? ""] ?? "Update", body: n.body.slice(0, 180), tag: n.id, url: n.kind === "checkin" ? "./?checkin=1" : "./" });
  let sent = 0;
  await Promise.all(subs.map(async (s) => {
    try {
      await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, payload, { TTL: n.kind === "checkin" ? 60 * 30 : 60 * 60 * 12, urgency: "high" });
      sent++;
    } catch (e) {
      const code = (e as { statusCode?: number }).statusCode;
      if (code === 404 || code === 410) await db.from("push_subscriptions").delete().eq("id", s.id); // phone removed the app or turned alerts off
    }
  }));
  return new Response(JSON.stringify({ devices: subs.length, sent }), { status: 200, headers: { "Content-Type": "application/json" } });
});
