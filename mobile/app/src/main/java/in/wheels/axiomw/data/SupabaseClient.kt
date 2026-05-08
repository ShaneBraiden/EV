package `in`.wheels.axiomw.data

import `in`.wheels.axiomw.BuildConfig

/**
 * Repository selection.
 *
 * Three modes, picked in this order:
 *
 *  1. **Supabase** — when `SUPABASE_URL` + `SUPABASE_ANON_KEY` are set in
 *     `local.properties`. Real `postgres_changes` subscription via
 *     supabase-kt. The OEM-pitch path.
 *  2. **Local HTTP** — when `LOCAL_BACKEND_URL` is non-empty (default for
 *     debug builds: `http://10.0.2.2:8000` — the Android emulator alias
 *     for the host machine's localhost). Polls the FastAPI
 *     `/api/replay/<kind>` endpoint. The fully-local-no-cloud path.
 *  3. **Stub** — deterministic seed values; used in unit tests and as a
 *     last-resort fallback so the APK runs on a fresh emulator with no
 *     backend at all.
 */
object SupabaseClient {

    fun isSupabaseConfigured(): Boolean =
        BuildConfig.SUPABASE_URL.isNotBlank() &&
            BuildConfig.SUPABASE_ANON_KEY.isNotBlank()

    fun isLocalBackendConfigured(): Boolean =
        BuildConfig.LOCAL_BACKEND_URL.isNotBlank()

    fun provideRepository(): TelemetryRepository = when {
        isSupabaseConfigured() ->
            SupabaseTelemetryRepository(
                supabaseUrl = BuildConfig.SUPABASE_URL,
                supabaseAnonKey = BuildConfig.SUPABASE_ANON_KEY,
            )
        isLocalBackendConfigured() ->
            LocalHttpTelemetryRepository(baseUrl = BuildConfig.LOCAL_BACKEND_URL)
        else ->
            StubTelemetryRepository()
    }
}
