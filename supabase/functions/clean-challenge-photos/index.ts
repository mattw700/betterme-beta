// Daily cleanup: 60 days after a challenge ends, delete its photo from storage and clear the link on the challenge.
// Called by pg_cron (not the app). Auth: x-push-secret header = PUSH_WEBHOOK_SECRET. Deploy with JWT verification OFF.
// Secrets used: PUSH_WEBHOOK_SECRET (already set). SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are built in.
import { createClient } from "npm:@supabase/supabase-js@2";

const BUCKET = "challenge-photos";
const DAYS = 60;

Deno.serve(async (req) => {
  if (req.headers.get("x-push-secret") !== Deno.env.get("PUSH_WEBHOOK_SECRET")) return new Response("unauthorized", { status: 401 });
  const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const cutoff = new Date(Date.now() - DAYS * 86400000).toISOString().slice(0, 10); // ends_on is a date
  const { data: rows, error } = await db.from("challenges").select("id, photo_url").lt("ends_on", cutoff).not("photo_url", "is", null).limit(100);
  if (error) return new Response(JSON.stringify({ error: error.message }), { status: 500 });
  let removed = 0, cleared = 0;
  for (const c of rows ?? []) {
    const m = new RegExp(`/object/public/${BUCKET}/([^?#]+)$`).exec(c.photo_url ?? "");
    if (m) {
      const { error: re } = await db.storage.from(BUCKET).remove([decodeURIComponent(m[1])]);
      if (re) continue; // try again tomorrow, keep the link
      removed++;
    }
    // photo not in our bucket (or already gone): just clear the link so no broken image shows
    const { error: ue } = await db.from("challenges").update({ photo_url: null }).eq("id", c.id);
    if (!ue) cleared++;
  }
  return new Response(JSON.stringify({ checked: rows?.length ?? 0, removed, cleared }), { headers: { "Content-Type": "application/json" } });
});
