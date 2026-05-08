import { createClient, type SupabaseClient } from "@supabase/supabase-js";

/**
 * Lazily-initialised Supabase client.
 *
 * W1: returns null if env vars are missing (the dashboard renders placeholder
 * values labelled `mock — replaced W3`). Real init in W1-B1.3 once Intern A
 * has provisioned the project and emitted SUPABASE_URL + anon key.
 */
let _client: SupabaseClient | null = null;

export function getSupabase(): SupabaseClient | null {
    if (_client) return _client;
    const url = import.meta.env.VITE_SUPABASE_URL;
    const key = import.meta.env.VITE_SUPABASE_ANON_KEY;
    if (!url || !key) return null;
    _client = createClient(url, key, {
        realtime: {
            params: {
                eventsPerSecond: 30,
            },
        },
    });
    return _client;
}

/** Channel name for the live demo row (single tenant for the pitch). */
export const PITCH_DEMO_CHANNEL = "pitch_demo";
