import java.net.URI

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.hilt)
    alias(libs.plugins.ksp)
}

// Firebase configuration is optional for builds without a local project file.
if (file("src/dev/google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
    tasks.matching { it.name.contains("GoogleServices") && !it.name.contains("Dev") }.configureEach { enabled = false }
}

android {
    namespace = "com.bridge.app"
    compileSdk = 35

    val googleServerClientId = providers.gradleProperty("bridge.google.serverClientId")
        .orElse(providers.environmentVariable("BRIDGE_GOOGLE_SERVER_CLIENT_ID"))
        .getOrElse("")

    val devApiBaseUrl = providers.gradleProperty("bridge.dev.apiBaseUrl")
        .orElse(providers.environmentVariable("BRIDGE_DEV_API_BASE_URL"))
        .getOrElse("http://10.0.2.2:8001/")
        .trim().trimEnd('/') + "/"
    val devApiUri = URI(devApiBaseUrl)
    require(devApiUri.scheme in listOf("http", "https") && devApiUri.host != null &&
        devApiUri.rawUserInfo == null && devApiUri.rawQuery == null && devApiUri.rawFragment == null &&
        devApiUri.path == "/" && (devApiUri.port == -1 || devApiUri.port in 1..65535)) {
        "bridge.dev.apiBaseUrl must be an HTTP(S) server root URL without credentials, query or fragment."
    }

    defaultConfig {
        applicationId = "com.bridge.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
            resValue("string", "app_name", "Bridge Dev")
            resValue("string", "google_server_client_id", googleServerClientId)
            manifestPlaceholders["usesCleartextTraffic"] = "true"
            buildConfigField("String", "ENVIRONMENT", "\"dev\"")
            buildConfigField("String", "API_BASE_URL", "\"$devApiBaseUrl\"")
            buildConfigField("String", "GOOGLE_SERVER_CLIENT_ID", "\"$googleServerClientId\"")
            buildConfigField("boolean", "ALLOW_LOCAL_DEMO", "true")
        }
        create("stag") {
            dimension = "environment"
            applicationIdSuffix = ".stag"
            versionNameSuffix = "-stag"
            resValue("string", "app_name", "Bridge Staging")
            resValue("string", "google_server_client_id", googleServerClientId)
            manifestPlaceholders["usesCleartextTraffic"] = "false"
            buildConfigField("String", "ENVIRONMENT", "\"stag\"")
            buildConfigField("String", "API_BASE_URL", "\"https://api-stag.example.invalid/\"")
            buildConfigField("String", "GOOGLE_SERVER_CLIENT_ID", "\"$googleServerClientId\"")
            buildConfigField("boolean", "ALLOW_LOCAL_DEMO", "false")
        }
        create("prod") {
            dimension = "environment"
            resValue("string", "app_name", "Bridge")
            resValue("string", "google_server_client_id", googleServerClientId)
            manifestPlaceholders["usesCleartextTraffic"] = "false"
            buildConfigField("String", "ENVIRONMENT", "\"prod\"")
            buildConfigField("String", "API_BASE_URL", "\"https://api.example.invalid/\"")
            buildConfigField("String", "GOOGLE_SERVER_CLIENT_ID", "\"$googleServerClientId\"")
            buildConfigField("boolean", "ALLOW_LOCAL_DEMO", "false")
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
}

dependencies {
    implementation("com.google.firebase:firebase-messaging:24.1.0")
    implementation("androidx.work:work-runtime-ktx:2.10.0")
    implementation(project(":core:designsystem"))
    implementation(project(":core:datastore"))
    implementation(project(":core:network"))
    implementation(project(":feature:auth"))
    implementation(project(":feature:onboarding"))

    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.credentials)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    debugImplementation(libs.androidx.compose.ui.tooling)
    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)
}
