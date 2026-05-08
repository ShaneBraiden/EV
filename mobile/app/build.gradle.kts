plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.compose.compiler)
}

// Read SUPABASE_URL + SUPABASE_ANON_KEY from local.properties (kept out of
// version control via .gitignore). Falls back to empty strings — see
// SupabaseClient.provideRepository() for the no-config fallback path.
val localProps = java.util.Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "in.wheels.axiomw"
    compileSdk = 35

    defaultConfig {
        applicationId = "in.wheels.axiomw"
        minSdk = 28
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0-w1"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        // BuildConfig fields for repository selection.
        buildConfigField(
            "String",
            "SUPABASE_URL",
            "\"${localProps.getProperty("SUPABASE_URL", "")}\"",
        )
        buildConfigField(
            "String",
            "SUPABASE_ANON_KEY",
            "\"${localProps.getProperty("SUPABASE_ANON_KEY", "")}\"",
        )
    }

    buildTypes {
        debug {
            // Debug builds default to the Android emulator's host alias so
            // a fresh-installed APK can talk to a local FastAPI on the dev
            // machine without any Supabase setup.
            buildConfigField(
                "String",
                "LOCAL_BACKEND_URL",
                "\"${localProps.getProperty("LOCAL_BACKEND_URL", "http://10.0.2.2:8000")}\"",
            )
        }
        release {
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
            // Release builds: empty unless explicitly set in local.properties
            // (we don't want a release APK falling back to localhost).
            buildConfigField(
                "String",
                "LOCAL_BACKEND_URL",
                "\"${localProps.getProperty("LOCAL_BACKEND_URL", "")}\"",
            )
            // W6-B6.2 wires the release signing config from a keystore
            // referenced via local.properties.
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(platform(libs.supabase.bom))

    // Compose
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.foundation)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)

    // Lifecycle + nav
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)

    // Kotlinx
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)

    // Supabase
    implementation(libs.supabase.postgrest)
    implementation(libs.supabase.realtime)
    implementation(libs.ktor.client.core)
    implementation(libs.ktor.client.cio)

    debugImplementation(libs.androidx.compose.ui.tooling)
    testImplementation(libs.junit)
}
