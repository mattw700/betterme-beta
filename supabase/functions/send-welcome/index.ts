// Sends the welcome email (sign-in steps) to one member when Coach Kwan or the webmaster taps "Send welcome email".
// Called by the app with the signed-in staff member's token (JWT verification ON). Sends through the Resend API.
// Secrets (Supabase > Edge Functions > Secrets): RESEND_API_KEY. Optional: WELCOME_FROM, WELCOME_REPLY_TO.
import { createClient } from "npm:@supabase/supabase-js@2";

const APP = "https://bettermefitness.app";
const FROM = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
const REPLY_TO = Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app";
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));

// ---- template (same markup as supabase/email-templates/welcome.html) ----
// WELCOME-TEMPLATE-START
const render = (first: string, email: string) => `<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta name="supported-color-schemes" content="dark light">
<title>Welcome to BetterMe Fitness</title>
<style>
  body{margin:0;padding:0;background:#0B0B0C}
  @media (max-width:480px){.px{padding-left:20px!important;padding-right:20px!important}.h1m{font-size:24px!important}.bm{font-size:15px!important}.btn a{padding:16px 22px!important}}
</style>
</head>
<body style="margin:0;padding:0;background:#0B0B0C;-webkit-text-size-adjust:100%;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:#0B0B0C;">Coach Kwan set up your account. Here is how to sign in and book your first class. &#847;&#847;&#847;&#847;&#847;&#847;&#847;&#847;</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C" style="background:#0B0B0C;">
<tr><td align="center" style="padding:24px 12px;">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
    <tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:28px 24px 20px;">
      <img src="${APP}/logo.png" width="240" alt="BetterMe Fitness &amp; Performance" style="display:block;width:240px;max-width:80%;height:auto;border:0;outline:none;">
    </td></tr>
    <tr><td class="px" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:32px 40px 8px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;text-align:center;">
      <h1 class="h1m" style="margin:0 0 12px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-weight:400;font-size:28px;line-height:1.2;color:#FFFFFF;">Welcome${first ? ", " + esc(first) : ""}!</h1>
      <p class="bm" style="margin:0;font-size:16px;line-height:1.5;color:#ABABB0;">Coach Kwan set up your BetterMe account. Book classes, manage your membership and see what&rsquo;s new, all in one app.</p>
    </td></tr>
    <tr><td class="px btn" bgcolor="#151517" align="center" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:24px 40px 8px;">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center"><tr>
        <td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;">
          <a href="${APP}/?email=${encodeURIComponent(email)}" style="display:inline-block;padding:16px 36px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:17px;font-weight:700;color:#FFFFFF;text-decoration:none;">Open BetterMe</a>
        </td>
      </tr></table>
    </td></tr>
    <tr><td class="px" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:20px 40px 8px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;">
      <p style="margin:0 0 10px;font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;font-size:16px;color:#FFFFFF;text-align:center;">Get started in 4 steps</p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
        <tr><td width="36" valign="top" style="padding:8px 0;font-family:'Russo One',Impact,Arial,sans-serif;font-size:18px;color:#E6373C;">1</td><td style="padding:8px 0;font-size:15px;line-height:1.5;color:#FFFFFF;">Open <b>bettermefitness.app</b> and enter this email: <b>${esc(email)}</b>. Use this exact address so your membership is linked.</td></tr>
        <tr><td width="36" valign="top" style="padding:8px 0;font-family:'Russo One',Impact,Arial,sans-serif;font-size:18px;color:#E6373C;">2</td><td style="padding:8px 0;font-size:15px;line-height:1.5;color:#FFFFFF;">We email you a 6-digit code. Type it in. New here? Choose <b>Create account</b> with the same email.</td></tr>
        <tr><td width="36" valign="top" style="padding:8px 0;font-family:'Russo One',Impact,Arial,sans-serif;font-size:18px;color:#E6373C;">3</td><td style="padding:8px 0;font-size:15px;line-height:1.5;color:#FFFFFF;">Sign the waiver and set up your profile, including your phone number.</td></tr>
        <tr><td width="36" valign="top" style="padding:8px 0;font-family:'Russo One',Impact,Arial,sans-serif;font-size:18px;color:#E6373C;">4</td><td style="padding:8px 0;font-size:15px;line-height:1.5;color:#FFFFFF;">Pick or renew your membership, then book your first class.</td></tr>
      </table>
    </td></tr>
    <tr><td class="px" bgcolor="#151517" style="background:#151517;border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;padding:12px 40px 32px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;text-align:center;">
      <p style="margin:0 0 8px;font-size:14px;line-height:1.5;color:#ABABB0;"><b style="color:#FFFFFF;">Tip for iPhone:</b> open the link in Safari, tap Share, then <b>Add to Home Screen</b>. It works like an app and can send you class reminders.</p>
      <p style="margin:0;font-size:13px;line-height:1.5;color:#ABABB0;">Questions? Just reply to this email.</p>
    </td></tr>
    <tr><td align="center" bgcolor="#0F0F11" style="background:#0F0F11;border:1px solid #2A2A2E;border-radius:0 0 20px 20px;padding:18px 24px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;font-size:12px;line-height:1.5;color:#ABABB0;">
      BetterMe Fitness &amp; Performance
    </td></tr>
  </table>
</td></tr>
</table>
</body>
</html>`;
// WELCOME-TEMPLATE-END

const json = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type" } });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return json({});
  const auth = req.headers.get("Authorization") ?? "";
  const url = Deno.env.get("SUPABASE_URL")!;
  // who is calling? only Coach Kwan or the webmaster
  const asUser = createClient(url, Deno.env.get("SUPABASE_ANON_KEY")!, { global: { headers: { Authorization: auth } } });
  const { data: u } = await asUser.auth.getUser();
  if (!u?.user) return json({ error: "Sign in again." }, 401);
  const { data: staff } = await asUser.rpc("is_staff");
  if (staff !== true) return json({ error: "Only Coach Kwan or the webmaster can send this." }, 403);

  let body: { email?: string };
  try { body = await req.json(); } catch { return json({ error: "Bad request." }, 400); }
  const email = String(body.email ?? "").trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return json({ error: "That email address looks wrong." }, 400);

  const db = createClient(url, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  // only people already in the app: an account or an imported client
  const [{ data: prof }, { data: imp }] = await Promise.all([
    db.from("profiles").select("id, name, role").ilike("email", email.replace(/[\\%_]/g, "\\$&")).limit(1),
    db.from("imported_members").select("name").eq("email", email).limit(1),
  ]);
  const name = prof?.[0]?.name || imp?.[0]?.name || "";
  if (!prof?.length && !imp?.length) return json({ error: "That person isn't in your members list." }, 404);

  // guard against double taps: once every 2 minutes per person
  const { data: last } = await db.from("welcome_log").select("sent_at").eq("email", email).maybeSingle();
  if (last && Date.now() - Date.parse(last.sent_at) < 120000) return json({ error: "Just sent. Give it a couple of minutes.", sent_at: last.sent_at }, 429);

  const first = String(name).trim().split(/\s+/)[0] ?? "";
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: FROM, to: [email], reply_to: REPLY_TO, subject: `Welcome to BetterMe Fitness${first ? ", " + first : ""}`, html: render(first, email) }),
  });
  if (!r.ok) return json({ error: "The email service refused it. Try again in a minute." }, 502);

  const sent_at = new Date().toISOString();
  await db.from("welcome_log").upsert({ email, sent_at, sent_by: u.user.id });
  return json({ ok: true, sent_at });
});
