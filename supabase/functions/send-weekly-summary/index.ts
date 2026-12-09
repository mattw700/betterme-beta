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
  const F = "font-family:'Russo One',Impact,'Arial Black',Arial,sans-serif;";
  const tile = (n: string | number, l: string, sub = "") => `<td width="33%" valign="top" style="padding:3px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" bgcolor="#1B1B1E" style="background:#1B1B1E;border:1px solid #3A1D1F;border-radius:14px;padding:16px 4px 12px;"><div style="${F}font-size:30px;line-height:1.1;color:#FFFFFF;">${esc(n)}</div><div style="font-size:13px;color:#ABABB0;margin-top:4px;">${esc(l)}</div>${sub}</td></tr></table></td>`;
  const tiles = (a: string[]) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:8px;"><tr>${a.join("")}</tr></table>`;
  const head = (t: string) => `<p style="margin:26px 0 0;${F}font-size:15px;letter-spacing:1px;text-transform:uppercase;color:#E6373C;">${esc(t)}</p>`;
  const chip = (t: string) => `<span style="display:inline-block;margin:6px 6px 0 0;padding:7px 14px;background:#1B1B1E;border:1px solid #3A1D1F;border-radius:999px;font-size:14px;font-weight:600;color:#FFFFFF;">${esc(t)}</span>`;
  const row = (name: string, tag: string, red: boolean, i = 1) => `<tr><td style="padding:11px 14px;${i ? "border-top:1px solid #2A2A2E;" : ""}font-size:15px;font-weight:600;color:#FFFFFF;">${esc(name)}</td><td align="right" style="padding:11px 14px;${i ? "border-top:1px solid #2A2A2E;" : ""}"><span style="display:inline-block;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;white-space:nowrap;background:${red ? "#3A1416" : "#26262A"};color:${red ? "#FF6B70" : "#ABABB0"};">${esc(tag)}</span></td></tr>`;
  const list = (rows: string[]) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:8px;background:#1B1B1E;border:1px solid #3A1D1F;border-radius:14px;">${rows.join("")}</table>`;
  const delta = d.prev_fill_pct != null ? (d.booked === d.prev_booked ? `<div style="font-size:12px;font-weight:700;color:#ABABB0;margin-top:2px;">same as before</div>` : `<div style="font-size:12px;font-weight:700;margin-top:2px;color:${d.booked > d.prev_booked ? "#4CD08A" : "#FF6B70"};">${d.booked > d.prev_booked ? "&#9650;" : "&#9660;"} ${Math.abs(d.booked - d.prev_booked)} ${d.booked > d.prev_booked ? "more" : "fewer"}</div>`) : "";
  const due = (d.payment_due ?? []).map((x: any) => x.name), quiet = d.lapsed?.names ?? [], qn = d.lapsed?.count ?? 0;
  const msg = [...due.map((n: string) => [n, "Payment due", true]), ...quiet.slice(0, 8).map((n: string) => [n, "3+ weeks away", false])].map((r: any, i) => row(r[0], r[1], r[2], i ? 1 : 0));

  const empty = (nx.empty ?? []).slice(0, 6).map((x: any, i: number) => row(x.name, x.at, false, i ? 1 : 0));
  const nudge = due.length + qn;
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><link href="https://fonts.googleapis.com/css2?family=Russo+One&amp;family=Inter:wght@400;600;700&amp;display=swap" rel="stylesheet"><title>Your week at BetterMe</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:24px;"><img src="${APP}/logo.png" width="200" alt="BetterMe Fitness &amp; Performance" style="display:block;width:200px;max-width:70%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border:1px solid #2A2A2E;border-top:0;border-radius:0 0 20px 20px;padding:28px 22px 30px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;">
<h1 style="margin:0 0 2px;${F}font-weight:400;font-size:26px;line-height:1.2;color:#FFFFFF;">Your week${first ? ", " + esc(first) : ""}</h1>
<p style="margin:0;font-size:15px;color:#ABABB0;">${day(d.start)} to ${day(d.end)}</p>
${tiles([tile(d.booked, "bookings", delta), tile(d.new_members ?? 0, "new members"), tile(nudge, "to follow up")])}
${(d.new_names ?? []).length ? head("New members") + `<div>${(d.new_names as string[]).slice(0, 10).map(chip).join("")}</div>` : ""}
${msg.length ? head("Worth a message") + list(msg) + (qn > quiet.length ? `<div style="font-size:13px;color:#ABABB0;margin-top:8px;">+${qn - quiet.length} more not shown</div>` : "") : ""}
${head("Coming up")}${tiles([tile(nx.classes ?? 0, "classes"), tile(nx.booked ?? 0, "spots booked"), tile(nx.open ?? 0, "open spots")])}
${empty.length ? `<p style="margin:14px 0 0;font-size:13px;color:#ABABB0;">Nobody booked yet</p>` + list(empty) : ""}
${(d.sales?.count ?? 0) ? head("Sales") + tiles([tile(usd(d.sales.cents), "from " + d.sales.count + " purchase" + (d.sales.count === 1 ? "" : "s"))]).replace('width="33%"', 'width="100%"') : ""}
<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:28px auto 0;"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}" style="display:inline-block;padding:14px 30px;font-size:16px;font-weight:700;color:#FFFFFF;text-decoration:none;">Open BetterMe</a></td></tr></table>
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
  // Kwan can switch the email off in the app (Today > Last week > Details). Stored in business_settings.rules.weeklyEmail.
  const { data: bs } = await createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!).from("business_settings").select("rules").eq("id", 1).maybeSingle();
  if (bs?.rules?.weeklyEmail === false && !body.start) return json({ ok: true, skipped: "off" });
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
