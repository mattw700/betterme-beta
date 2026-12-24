// Sends Coach Kwan's campaign emails (patch 044). Who gets what, and never twice, is decided in the database (campaign_claim).
// Callers: pg_cron (x-push-secret header), the app as Coach Kwan ({action:"send"} right after publishing, or {action:"test"}),
// and mail apps' one-click unsubscribe (POST ?u=<token>). Deploy with JWT verification OFF.
// Secrets (already set): RESEND_API_KEY, PUSH_WEBHOOK_SECRET. Optional: CAMPAIGN_REPLY_TO.
import { createClient } from "npm:@supabase/supabase-js@2";
import { APP, type Block, type Campaign, plain, render } from "./email.ts";

const FROM = "BetterMe Fitness <hello@mail.bettermefitness.app>";
const REPLY_TO = Deno.env.get("CAMPAIGN_REPLY_TO") ?? "info@bettermefitness.app";
const URL_ = Deno.env.get("SUPABASE_URL")!;
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info" };
const out = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", ...cors } });
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function mail(to: string, c: Campaign, token: string, key?: string) {
  const link = `${APP}/news/unsubscribe.html?u=${token}`;
  return fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}`, "Content-Type": "application/json", ...(key ? { "Idempotency-Key": key } : {}) },
    body: JSON.stringify({
      from: FROM, to: [to], reply_to: REPLY_TO, subject: c.subject, html: render(c, link), text: plain(c, link),
      headers: token ? { "List-Unsubscribe": `<${URL_}/functions/v1/send-campaign?u=${token}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" } : {},
    }),
  });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return out({});
  if (req.method !== "POST") return out({ error: "Not found." }, 404);
  const db = createClient(URL_, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

  const u = new URL(req.url).searchParams.get("u");
  if (u) { await db.rpc("campaign_unsub", { p_token: u }); return out({ ok: true }); }

  const secret = Deno.env.get("PUSH_WEBHOOK_SECRET");
  if (!secret || req.headers.get("x-push-secret") !== secret) {
    const auth = req.headers.get("Authorization") ?? "";
    const asUser = createClient(URL_, Deno.env.get("SUPABASE_ANON_KEY")!, { global: { headers: { Authorization: auth } } });
    const { data: who } = auth ? await asUser.auth.getUser(auth.replace(/^Bearer /i, "")) : { data: null };
    if (!who?.user?.email) return out({ error: "Sign in again." }, 401);
    const { data: coach } = await asUser.rpc("is_coach");
    if (coach !== true) return out({ error: "Only Coach Kwan can send campaigns." }, 403);
    // deno-lint-ignore no-explicit-any
    let b: any = {}; try { b = await req.json(); } catch { /* handled below */ }
    if (b?.action === "test") {
      if (!Array.isArray(b.blocks) || JSON.stringify(b.blocks).length > 60000) return out({ error: "Bad request." }, 400);
      const r = await mail(who.user.email, { subject: "[Test] " + String(b.subject || "No subject").slice(0, 90), pub: "email", slug: "", blocks: b.blocks as Block[] }, "");
      return r.ok ? out({ ok: true, email: who.user.email }) : out({ error: "The email service refused it. Try again in a minute." }, 502);
    }
  }

  const { data: due, error } = await db.rpc("campaign_claim", { p_max: 40 });
  if (error) return out({ error: error.message }, 500);
  let sent = 0;
  for (const g of due ?? []) {
    let ok = false, wait = 0, why = "";
    try {
      const r = await mail(g.email, g as Campaign, g.token, `campaign-${g.id}`);
      ok = r.ok;
      if (!ok) {
        why = (await r.text()).slice(0, 200);
        wait = r.status === 429 ? (/quota/i.test(why) ? 60 : 1) : r.status >= 500 || r.status === 401 || r.status === 403 ? 5 : 0;
      }
    } catch (e) { why = String(e); wait = 5; }
    await db.rpc("campaign_result", { p_id: g.id, p_ok: ok, p_error: why, p_wait: wait });
    if (ok) sent++;
    await sleep(600);   // the email service allows about 2 a second
  }
  await db.rpc("campaign_start_due");
  return out({ sent, tried: (due ?? []).length });
});
