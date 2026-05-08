# Compose + supabase-kt — ProGuard rules.
# Tightened in W6-B6.2 once the release build is wired.

-keep class kotlinx.serialization.** { *; }
-keepattributes Signature, *Annotation*, EnclosingMethod, InnerClasses

-keep class io.github.jan.supabase.** { *; }
-keep class io.ktor.** { *; }

-dontwarn org.slf4j.**
