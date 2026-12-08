// Sends the "thanks for coming" email and the 2-week nudge to guests. Called hourly by pg_cron (patch 018), not by the app.
// Auth: x-push-secret header = PUSH_WEBHOOK_SECRET (same as send-push). Deploy with JWT verification OFF.
// Who is due, and the one-email-per-guest rule, live in the database function guest_followup_claim.
// Secrets: RESEND_API_KEY, PUSH_WEBHOOK_SECRET (already set). Optional: WELCOME_FROM, WELCOME_REPLY_TO.
import { createClient } from "npm:@supabase/supabase-js@2";
import { APP, render } from "./email.ts";

const FROM = Deno.env.get("WELCOME_FROM") ?? "BetterMe Fitness <hello@mail.bettermefitness.app>";
const REPLY_TO = Deno.env.get("WELCOME_REPLY_TO") ?? "kwan@bettermefitness.app";

Deno.serve(async (req) => {
  if (req.headers.get("x-push-secret") !== Deno.env.get("PUSH_WEBHOOK_SECRET")) return new Response("unauthorized", { status: 401 });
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
          html: render(first, g.class_name, prices, off, optout, nudge),
          headers: { "List-Unsubscribe": `<${optout}>` },
        }),
      });
      if (r.ok) sent++; else await db.rpc("guest_followup_release", { p_id: g.id, p_nudge: nudge });
    }
  }
  return new Response(JSON.stringify({ sent, tried }), { headers: { "Content-Type": "application/json" } });
});
