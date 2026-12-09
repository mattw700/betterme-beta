// Sends the "thanks for coming" email and the 2-week nudge to guests. Called hourly by pg_cron (patch 024), not by the app.
// Auth: x-push-secret header = PUSH_WEBHOOK_SECRET (cron), or the coach's own sign-in token (manual send). Deploy with JWT verification OFF.
// Who is due, and the one-email-per-guest rule, live in the database function guest_followup_claim.
// Secrets: RESEND_API_KEY, PUSH_WEBHOOK_SECRET (already set). Optional: WELCOME_FROM, WELCOME_REPLY_TO.
import { createClient } from "npm:@supabase/supabase-js@2";
import { APP, render } from "./email.ts";

const FROM = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
const REPLY_TO = Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app";

Deno.serve(async (req) => {
  const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info" };
  const out = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", ...cors } });
  if (req.method === "OPTIONS") return out({});
  if (req.headers.get("x-push-secret") !== Deno.env.get("PUSH_WEBHOOK_SECRET")) return await manual(req, out);
  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const { data: bs } = await db.from("business_settings").select("prices, rules").eq("id", 1).maybeSingle();
  const prices = (bs?.prices ?? {}) as Record<string, number>;
  const off = Number((bs?.rules as Record<string, unknown> | null)?.founderOff ?? 0) || 0;
  let sent = 0, tried = 0;
  for (const nudge of [false, true]) {
    const { data: due, error } = await db.rpc(nudge ? "guest_nudge_claim" : "guest_followup_claim", { p_max: 20 });
    if (error) return new Response(JSON.stringify({ error: error.message }), { status: 500 });
    for (const g of (due ?? []) as { id: string; token: string; guest_name: string; guest_email: string; class_name: string }[]) {
      tried++;
      const first = String(g.guest_name ?? "").trim().split(/\s+/)[0] ?? "";
      const optout = `${APP}/#/optout/${g.token}`;
      const r = await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          from: FROM, to: [g.guest_email], reply_to: REPLY_TO,
          subject: nudge ? "Ready for your next BetterMe class?" : "Thanks for training with us at BetterMe",
          html: render(first, prices, off, optout, nudge),
          headers: { "List-Unsubscribe": `<${optout}>` },
        }),
      });
      if (r.ok) sent++; else await db.rpc("guest_followup_release", { p_id: g.id, p_nudge: nudge });
    }
  }
  return new Response(JSON.stringify({ sent, tried }), { headers: { "Content-Type": "application/json" } });
});

// Coach taps "Send marketing email" on a guest lead. Runs as the signed-in caller; the database function checks they are the coach.
async function manual(req: Request, out: (o: unknown, status?: number) => Response) {
  const auth = req.headers.get("Authorization") ?? "";
  if (!auth) return out({ error: "Sign in again." }, 401);
  const asUser = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY")!, { global: { headers: { Authorization: auth } } });
  const { data: u } = await asUser.auth.getUser();
  if (!u?.user) return out({ error: "Sign in again." }, 401);
  let id = "";
  try { id = String((await req.json()).id ?? ""); } catch { /* handled below */ }
  if (!/^[0-9a-f-]{36}$/i.test(id)) return out({ error: "Bad request." }, 400);
  const { data: rows, error } = await asUser.rpc("guest_marketing_claim", { p_id: id });
  const g = Array.isArray(rows) ? rows[0] : rows;
  if (error || !g) return out({ error: error?.message ?? "Could not send." }, 400);
  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const { data: bs } = await db.from("business_settings").select("prices, rules").eq("id", 1).maybeSingle();
  const optout = `${APP}/#/optout/${g.token}`;
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from: FROM, to: [g.guest_email], reply_to: REPLY_TO, subject: "Ready for your next BetterMe class?",
      html: render(String(g.guest_name ?? "").trim().split(/\s+/)[0] ?? "", (bs?.prices ?? {}) as Record<string, number>, Number((bs?.rules as Record<string, unknown> | null)?.founderOff ?? 0) || 0, optout, true),
      headers: { "List-Unsubscribe": `<${optout}>` },
    }),
  });
  if (!r.ok) { await asUser.rpc("guest_marketing_release", { p_id: id }); return out({ error: "The email service refused it. Try again in a minute." }, 502); }
  return out({ ok: true, email: g.guest_email });
}
