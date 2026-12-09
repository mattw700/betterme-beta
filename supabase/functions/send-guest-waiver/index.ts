// Emails a guest their waiver link. Called by the app with the signed-in member's token (JWT verification ON).
// The member (or Coach Kwan) must own the guest: the lookup runs as the caller through guest_waiver_status / guest_waiver_link,
// which only return that member's own guests (the coach sees all). The link token never goes through the app for this email.
// Secrets: RESEND_API_KEY (already set). Optional: WELCOME_FROM, WELCOME_REPLY_TO (same as send-welcome).
import { createClient } from "npm:@supabase/supabase-js@2";

const APP = "https://bettermefitness.app";
const FROM = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
const REPLY_TO = Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app";
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const json = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type" } });

const render = (guest: string, host: string, cls: string, when: string, link: string) => `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>Sign your waiver</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;"><img src="${APP}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px 32px 8px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;text-align:center;">
<h1 style="margin:0 0 12px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-weight:400;font-size:26px;line-height:1.2;color:#FFFFFF;">Hi ${esc(guest)}!</h1>
<p style="margin:0;font-size:16px;line-height:1.5;color:#ABABB0;">${esc(host)} invited you to <b style="color:#FFFFFF;">${esc(cls)}</b>${when ? ", " + esc(when) : ""} at BetterMe Fitness. Please sign the waiver before you come. It takes about a minute, no account needed.</p></td></tr>
<tr><td align="center" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:24px 32px 32px;">
<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${link}" style="display:inline-block;padding:16px 36px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">Sign my waiver</a></td></tr></table>
<p style="margin:16px 0 0;font-family:Inter,Arial,sans-serif;font-size:13px;line-height:1.5;color:#ABABB0;">Questions? Just reply to this email.</p></td></tr>
<tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:Inter,Arial,sans-serif;font-size:12px;color:#ABABB0;">BetterMe Fitness &amp; Performance</td></tr>
</table></td></tr></table></body></html>`;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return json({});
  const auth = req.headers.get("Authorization") ?? "";
  const asUser = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY")!, { global: { headers: { Authorization: auth } } });
  const { data: u } = await asUser.auth.getUser();
  if (!u?.user) return json({ error: "Sign in again." }, 401);
  let body: { class_id?: string };
  try { body = await req.json(); } catch { return json({ error: "Bad request." }, 400); }
  const cid = String(body.class_id ?? "");
  if (!/^[0-9a-f-]{36}$/i.test(cid)) return json({ error: "Bad request." }, 400);

  // the caller's own guest for this class (the coach: the first unsigned one)
  const { data: rows } = await asUser.rpc("guest_waiver_status", { p_class: cid });
  const mine = (rows ?? []).find((r: { host_id: string; signed: boolean }) => r.host_id === u.user.id && !r.signed) ?? (rows ?? []).find((r: { signed: boolean }) => !r.signed);
  if (!mine) return json({ error: "There is no unsigned guest on that class." }, 404);
  const { data: link, error: le } = await asUser.rpc("guest_waiver_email_claim", { p_id: mine.id });
  if (le || !link) return json({ error: le?.message ?? "Guest not found." }, le ? 429 : 404);

  const [{ data: c }, { data: me }] = await Promise.all([
    asUser.from("classes").select("name, starts_at").eq("id", cid).maybeSingle(),
    asUser.from("profiles").select("name").eq("id", u.user.id).maybeSingle(),
  ]);
  const when = c?.starts_at ? new Date(c.starts_at).toLocaleString("en-US", { timeZone: "America/Chicago", weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
  const first = String(link.guest_name ?? "").trim().split(/\s+/)[0] ?? "";
  const host = String(me?.name ?? "A friend").trim().split(/\s+/)[0];

  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: FROM, to: [link.email], reply_to: REPLY_TO, subject: "Please sign your BetterMe waiver", html: render(first, host, c?.name ?? "class", when, `${APP}/#/waiver/${link.token}`) }),
  });
  if (!r.ok) return json({ error: "The email service refused it. Try again in a minute." }, 502);
  return json({ ok: true, email: link.email });
});
