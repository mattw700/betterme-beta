// Receives ClassPass booking / cancellation emails (forwarded from Kwan's Gmail to a private Resend inbound address) and puts the rider on the class roster.
// Resend calls this with an "email.received" webhook (no body in it); we fetch the email, read it, and call the database function classpass_apply.
// Deploy with JWT verification OFF (Resend cannot send a Supabase JWT). The request is trusted only if it carries a valid Resend (Svix) signature,
// and only emails sent to the private inbound address and written by noreply@info.classpass.com are read; everything else is logged "ignored".
// Secrets: RESEND_API_KEY (already set), CLASSPASS_WEBHOOK_SECRET (Resend webhook signing secret, whsec_...), CLASSPASS_INBOUND_TO (the private address).
// Optional: CLASSPASS_REQUIRE_DKIM=1 refuses mail whose Authentication-Results does not show dkim=pass for info.classpass.com (turn on once a real email shows the header is there).
import { createClient } from "npm:@supabase/supabase-js@2";
import { classify, fromClassPass, parse, toText } from "../_shared/classpass.ts";

const json = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json" } });

async function verifySvix(req: Request, body: string): Promise<boolean> {
  const secret = Deno.env.get("CLASSPASS_WEBHOOK_SECRET") ?? "";
  const id = req.headers.get("svix-id"), ts = req.headers.get("svix-timestamp"), sigs = req.headers.get("svix-signature");
  if (!secret || !id || !ts || !sigs) return false;
  if (Math.abs(Date.now() / 1000 - Number(ts)) > 300) return false;
  const raw = Uint8Array.from(atob(secret.replace(/^whsec_/, "")), (c) => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("raw", raw, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(`${id}.${ts}.${body}`)));
  const want = btoa(String.fromCharCode(...mac));
  return sigs.split(" ").some((s) => { const [v, sig] = s.split(","); return v === "v1" && sig === want; });
}

const addrs = (v: unknown): string[] => (Array.isArray(v) ? v : [v]).flatMap((x) => (typeof x === "string" ? [x] : x && typeof x === "object" && "email" in x ? [String((x as { email: string }).email)] : [])).map((s) => s.toLowerCase());

Deno.serve(async (req) => {
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  const body = await req.text();
  if (!(await verifySvix(req, body))) return json({ error: "bad signature" }, 401);
  let ev: { type?: string; data?: { email_id?: string; message_id?: string; to?: unknown; from?: string; subject?: string } };
  try { ev = JSON.parse(body); } catch { return json({ error: "bad json" }, 400); }
  if (ev.type !== "email.received" || !ev.data?.email_id) return json({ ok: true, skipped: ev.type ?? "no type" });

  const mine = (Deno.env.get("CLASSPASS_INBOUND_TO") ?? "").toLowerCase();
  if (!mine || !addrs(ev.data.to).some((a) => a.includes(mine))) return json({ ok: true, skipped: "not our address" });

  const r = await fetch(`https://api.resend.com/emails/receiving/${ev.data.email_id}`, { headers: { Authorization: `Bearer ${Deno.env.get("RESEND_API_KEY")}` } });
  if (!r.ok) return json({ error: "could not fetch the email" }, 502);   // Resend retries the webhook
  const m = await r.json() as { from?: string; subject?: string; text?: string; html?: string; headers?: Record<string, string> | { name: string; value: string }[] };

  const subject = m.subject ?? ev.data.subject ?? "";
  const bodyText = m.text || m.html || "";
  const headers = Array.isArray(m.headers) ? Object.fromEntries(m.headers.map((h) => [h.name.toLowerCase(), h.value])) : Object.fromEntries(Object.entries(m.headers ?? {}).map(([k, v]) => [k.toLowerCase(), String(v)]));
  const authRes = (headers["authentication-results"] ?? "").slice(0, 500);

  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const message = ev.data.message_id || ev.data.email_id;
  const apply = (kind: string, p: Partial<ReturnType<typeof parse>> = {}, why?: string) =>
    db.rpc("classpass_apply", {
      p_message: message, p_kind: kind, p_reservation: p.reservation ?? null, p_class_name: p.className ?? null, p_location: p.location ?? null,
      p_local_start: p.localStart ?? null, p_name: p.name ?? null, p_email: p.email ?? null, p_auth: (why ? why + " | " : "") + authRes,
    });

  const fromOk = fromClassPass(m.from ?? ev.data.from ?? "", toText(bodyText));
  const dkimOk = !Deno.env.get("CLASSPASS_REQUIRE_DKIM") || /dkim=pass[^;]*info\.classpass\.com/i.test(authRes);
  if (!fromOk || !dkimOk || classify(subject) === "other") {
    const { data, error } = await apply("other", {}, !fromOk ? "sender is not ClassPass" : !dkimOk ? "DKIM not verified" : "subject not a booking");
    return error ? json({ error: error.message }, 500) : json({ ok: true, result: data });
  }
  const p = parse(subject, bodyText);
  const { data, error } = await apply(p.kind, p);
  if (error) return json({ error: error.message }, 500);
  return json({ ok: true, result: data, kind: p.kind });
});
