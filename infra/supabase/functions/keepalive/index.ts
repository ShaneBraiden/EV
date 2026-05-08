// Supabase Edge Function — no-op heartbeat. Hit it on a 6-day schedule
// from any cron source (cron-job.org, a self-hosted scheduler, or the
// team's CI of choice; `make supabase-keepalive` runs it manually).
//
// Defeats the Supabase Free-tier 7-day auto-pause. Stamps the
// `axiom_w.audit_log` table so the team can prove the cron ran
// (see `docs/RUNBOOK.md` §2).

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

interface KeepaliveResponse {
    ok: true;
    stamped_at: string;
}

Deno.serve(async (_req) => {
    const url = Deno.env.get("SUPABASE_URL")!;
    const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const supabase = createClient(url, key);

    const stampedAt = new Date().toISOString();
    const { error } = await supabase
        .schema("axiom_w")
        .from("audit_log")
        .insert({ kind: "keepalive", payload: { stamped_at: stampedAt } });

    if (error) {
        return new Response(JSON.stringify({ ok: false, error: error.message }), {
            status: 500,
            headers: { "content-type": "application/json" },
        });
    }

    const body: KeepaliveResponse = { ok: true, stamped_at: stampedAt };
    return new Response(JSON.stringify(body), {
        status: 200,
        headers: { "content-type": "application/json" },
    });
});
