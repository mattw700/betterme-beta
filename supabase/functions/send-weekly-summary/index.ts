// Emails Coach Kwan the weekly summary (last Mon-Sun plus the week ahead). Started every Monday by pg_cron (see supabase/patch_016_cron.sql).
// Auth: header x-push-secret must equal the PUSH_WEBHOOK_SECRET secret (same one send-push uses). Deploy with JWT verification OFF.
// Secrets: RESEND_API_KEY (already set). Optional: WELCOME_FROM, WELCOME_REPLY_TO. Sends only to the coach's profile email.
import { createClient } from "npm:@supabase/supabase-js@2";

const APP = "https://bettermefitness.app";
const FROM = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const day = (s: string) => { const [, m, d] = s.split("-").map(Number); return `${MN[m - 1]} ${d}`; };
const usd = (c: number) => "$" + (c / 100).toFixed(2).replace(/\.00$/, "");
const json = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json" } });

// WEEKLY-TEMPLATE-START
export const render = (first: string, d: any) => {
  const nx = d.next ?? {};
  const names = (a: string[]) => a.length ? esc(a.slice(0, 8).join(", ")) + (a.length > 8 ? ` +${a.length - 8} more` : "") : "";
  const block = (title: string, body: string) => `<p style="margin:22px 0 6px;font-family:'Russo One',Impact,Arial,sans-serif;font-size:16px;color:#E6373C;">${esc(title)}</p><p style="margin:0;font-size:16px;line-height:1.5;color:#FFFFFF;">${body}</p>`;
  const newN = d.new_members ?? 0, due = (d.payment_due ?? []).map((x: any) => x.name), quiet = d.lapsed?.names ?? [], qn = d.lapsed?.count ?? 0;
  const empty = (nx.empty ?? []).map((x: any) => `${x.name} ${x.at}`);
  const attn = [
    due.length ? `<b>${esc(due.length)} to pay:</b> ${names(due)}` : "",
    qn ? `<b>${esc(qn)} haven&rsquo;t booked in 3+ weeks:</b> ${names(quiet)}` : "",
  ].filter(Boolean);
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><link href="https://fonts.googleapis.com/css2?family=Russo+One&amp;family=Inter:wght@400;600;700&amp;display=swap" rel="stylesheet"><title>Your week at BetterMe</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:24px;"><img src="${APP}/logo.png" width="200" alt="BetterMe Fitness &amp; Performance" style="display:block;width:200px;max-width:70%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border:1px solid #2A2A2E;border-top:0;border-radius:0 0 20px 20px;padding:28px 28px 30px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;">
<h1 style="margin:0 0 4px;font-family:'Russo One',Impact,Arial,sans-serif;font-weight:400;font-size:24px;line-height:1.2;color:#FFFFFF;">Your week${first ? ", " + esc(first) : ""}</h1>
<p style="margin:0 0 6px;font-size:15px;color:#ABABB0;">${day(d.start)} to ${day(d.end)}</p>
${block("Last week", `<b>${esc(d.booked)}</b> bookings across <b>${esc(d.held)}</b> classes${d.prev_fill_pct != null ? ` (${d.booked >= d.prev_booked ? "up" : "down"} from ${esc(d.prev_booked)} the week before)` : ""}.`)}
${block("New members", newN ? `<b>${esc(newN)}</b> joined: ${names(d.new_names ?? [])}.` : "No new sign-ups this week.")}
${attn.length ? block("Worth a message", attn.join("<br><br>")) : ""}
${block("Coming up", `<b>${esc(nx.classes ?? 0)}</b> classes next week, <b>${esc(nx.booked ?? 0)}</b> spots booked so far.${empty.length ? `<br><span style="color:#ABABB0;">Nobody booked yet: ${names(empty)}</span>` : ""}`)}
${(d.sales?.count ?? 0) ? block("Sales", `<b>${usd(d.sales.cents)}</b> from ${esc(d.sales.count)} purchase${d.sales.count === 1 ? "" : "s"}.`) : ""}
<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:26px auto 0;"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}" style="display:inline-block;padding:14px 30px;font-size:16px;font-weight:700;color:#FFFFFF;text-decoration:none;">Open BetterMe</a></td></tr></table>
</td></tr></table></td></tr></table></body></html>`;
};
// WEEKLY-TEMPLATE-END

// Monday of the last finished Mon-Sun week, in Chicago time.
const lastMonday = () => {
  const p = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  const d = new Date(p + "T12:00:00Z"); const iso = (d.getUTCDay() + 6) % 7;
  d.setUTCDate(d.getUTCDate() - 7 - iso); return d.toISOString().slice(0, 10);
};

Deno.serve(async (req) => {
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  const want = Deno.env.get("PUSH_WEBHOOK_SECRET");
  if (!want || req.headers.get("x-push-secret") !== want) return json({ error: "Not allowed." }, 401);
  let body: { start?: string } = {};
  try { body = await req.json(); } catch { /* empty body is fine */ }
  const start = /^\d{4}-\d{2}-\d{2}$/.test(body.start ?? "") ? body.start! : lastMonday();

  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const { data: d, error } = await db.rpc("weekly_summary_core", { p_start: start });
  if (error || !d) return json({ error: "Could not build the summary." }, 500);
  const { data: coach } = await db.from("profiles").select("name, email").eq("role", "coach").order("created_at").limit(1).maybeSingle();
  if (!coach?.email) return json({ error: "No coach email on file." }, 404);

  const first = String(coach.name ?? "").trim().split(/\s+/)[0] ?? "";
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: FROM, to: [coach.email], subject: `Your week at BetterMe: ${day(d.start)} to ${day(d.end)}`, html: render(first, d) }),
  });
  if (!r.ok) return json({ error: "The email service refused it." }, 502);
  return json({ ok: true, start });
});
