// Sends a phone notification for each new row in public.notices. Called by a database trigger, not by the app.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";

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
  plan: "Membership",
  share: "Shared classes",
  test: "Test notification",
  bookconf: "Booking confirmed",
  remind: "Class reminder",
  checkin: "Check in for class",
  checkinrecap: "Class check-ins",
  low: "Low on classes",
  renew: "Membership renewal",
};

webpush.setVapidDetails("https://bettermefitness.app", Deno.env.get("VAPID_PUBLIC_KEY")!, Deno.env.get("VAPID_PRIVATE_KEY")!);
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

Deno.serve(async (req) => {
  if (req.headers.get("x-push-secret") !== Deno.env.get("PUSH_WEBHOOK_SECRET")) return new Response("unauthorized", { status: 401 });
  let n: { id?: string; to_user?: string; kind?: string; body?: string };
  try { n = await req.json(); } catch { return new Response("bad request", { status: 400 }); }
  if (!n.to_user || !n.body) return new Response("nothing to send", { status: 200 });

  if (!n.to_user || !n.body) return new Response("nothing to send", { status: 200 });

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
