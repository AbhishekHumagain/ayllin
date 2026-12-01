plugins { id("com.android.application") }

android {
    namespace = "com.lumi.companion"
    compileSdk = 37
    defaultConfig {
        applicationId = "com.lumi.companion"
        minSdk = 31
        targetSdk = 37
        versionCode = 5
        versionName = "0.4.0"
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildTypes {
        release { isMinifyEnabled = false }
    }
}
// AGP 9 includes Kotlin support; no additional Kotlin/Compose plugin is needed.
