import { useEffect, useState } from "react";
import { getSupabase, PITCH_DEMO_CHANNEL } from "@/lib/supabase";

/**
 * Subscribe to a Supabase Realtime channel topic.
 *
 * W1: connection-state hook only — payload handling lands in
 * useTelemetry.ts (W2-B2.2).
 */
export function useChannel(topic: string = PITCH_DEMO_CHANNEL): {
    connected: boolean;
    error: string | null;
} {
    const [connected, setConnected] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const sb = getSupabase();
        if (!sb) {
            setError("VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY not set — showing mock UI.");
            return;
        }
        const ch = sb.channel(topic);
        ch.subscribe((status) => {
            setConnected(status === "SUBSCRIBED");
            if (status === "CHANNEL_ERROR" || status === "TIMED_OUT") {
                setError(`Realtime channel ${topic}: ${status}`);
            } else {
                setError(null);
            }
        });
        return () => {
            void ch.unsubscribe();
        };
    }, [topic]);

    return { connected, error };
}
