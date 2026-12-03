plugins { id("com.android.application") }

android {
    namespace = "com.ayllin.companion"
    compileSdk = 37
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "com.ayllin.companion"
        minSdk = 31
        targetSdk = 37
        buildConfigField("String", "DEFAULT_API_URL", "\"https://api.ayllin.abhishekhumagain.com.np\"")
        versionCode = 7
        versionName = "0.5.1"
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
