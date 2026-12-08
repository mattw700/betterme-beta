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
  const stat = (n: string | number, l: string) => `<td width="33%" align="center" style="padding:14px 4px;background:#1B1B1E;border:1px solid #2A2A2E;border-radius:14px;"><div style="font-family:'Russo One',Impact,Arial,sans-serif;font-size:28px;color:#FFFFFF;">${esc(n)}</div><div style="font-size:13px;color:#ABABB0;">${esc(l)}</div></td>`;
  const row = (a: string, b: string) => `<tr><td style="padding:9px 0;border-bottom:1px solid #2A2A2E;font-size:15px;color:#ABABB0;">${esc(a)}</td><td align="right" style="padding:9px 0 9px 12px;border-bottom:1px solid #2A2A2E;font-size:15px;font-weight:600;color:#FFFFFF;">${b}</td></tr>`;
  const head = (t: string) => `<p style="margin:22px 0 4px;font-family:'Russo One',Impact,Arial,sans-serif;font-size:16px;color:#E6373C;">${esc(t)}</p>`;
  const list = (a: string[]) => a.length ? esc(a.slice(0, 6).join(", ")) + (a.length > 6 ? ` +${a.length - 6} more` : "") : "None";
  const nx = d.next ?? {};
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>Your week at BetterMe</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;">
<tr><td align="center" bgcolor="#120C0D" style="background:#120C0D;border:1px solid #E6373C;border-radius:20px 20px 0 0;padding:24px;"><img src="${APP}/logo.png" width="200" alt="BetterMe Fitness &amp; Performance" style="display:block;width:200px;max-width:70%;height:auto;border:0;"></td></tr>
<tr><td bgcolor="#151517" style="background:#151517;border:1px solid #2A2A2E;border-top:0;border-radius:0 0 20px 20px;padding:28px 28px 30px;font-family:Inter,'Helvetica Neue',Arial,sans-serif;color:#FFFFFF;">
<h1 style="margin:0 0 4px;font-family:'Russo One',Impact,Arial,sans-serif;font-weight:400;font-size:24px;line-height:1.2;color:#FFFFFF;">Your week${first ? ", " + esc(first) : ""}</h1>
<p style="margin:0 0 18px;font-size:15px;color:#ABABB0;">${day(d.start)} to ${day(d.end)}${d.prev_fill_pct != null ? ` &middot; ${d.booked === d.prev_booked ? "same bookings as" : Math.abs(d.booked - d.prev_booked) + (d.booked > d.prev_booked ? " more" : " fewer") + " bookings than"} the week before` : ""}</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="6" border="0" style="margin:0 -6px;width:calc(100% + 12px);"><tr>${stat(d.booked, "booked")}${stat(d.fill_pct + "%", "full")}${stat(d.new_members, "new members")}</tr></table>
${head("Classes")}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
${row("Classes held", esc(d.held))}${row("Average booked per class", esc(d.avg))}${row("Busiest", d.busiest ? `${esc(d.busiest.name)}, ${esc(d.busiest.at)} (${esc(d.busiest.booked)}/${esc(d.busiest.cap)})` : "None")}${row("Classes with nobody booked", esc(d.empty_classes))}${d.slots?.best?.length ? row("Best times (last 4 weeks)", list(d.slots.best.map((x: any) => `${x.label} (${x.avg})`))) : ""}${d.slots?.weakest && d.slots.best.length > 1 ? row("Quietest time", `${esc(d.slots.weakest.label)} (${esc(d.slots.weakest.avg)})`) : ""}</table>
${head("Members")}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
${row("New this week", list(d.new_names ?? []))}${row("Total clients", esc(d.clients))}${row("Haven't booked in 3+ weeks", d.lapsed?.count ? `${esc(d.lapsed.count)}: ${list(d.lapsed.names)}` : "None")}${row("Payment due", list((d.payment_due ?? []).map((x: any) => x.name)))}</table>
${head("Sales")}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">${row("Purchases", esc(d.sales?.count ?? 0))}${row("Total", usd(d.sales?.cents ?? 0))}</table>
${head(`Week ahead, ${day(d.next_start)} to ${day(d.next_end)}`)}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
${row("Classes", esc(nx.classes ?? 0))}${row("Booked so far", esc(nx.booked ?? 0))}${row("Open spots", esc(nx.open ?? 0))}${row("Nobody booked yet", list((nx.empty ?? []).map((x: any) => `${x.name} ${x.at}`)))}</table>
<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:26px auto 0;"><tr><td align="center" bgcolor="#E6373C" style="background:#E6373C;border-radius:14px;"><a href="${APP}" style="display:inline-block;padding:14px 30px;font-size:16px;font-weight:700;color:#FFFFFF;text-decoration:none;">Open BetterMe</a></td></tr></table>
<p style="margin:22px 0 0;font-size:12px;line-height:1.5;color:#ABABB0;text-align:center;">Booked means signed up. The app doesn&rsquo;t track who showed up. This email is only for you and goes out Mondays.</p>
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
