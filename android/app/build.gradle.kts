plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.nick.friendsonly"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.nick.friendsonly"
        minSdk = 28
        targetSdk = 35
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.0.$versionCode"
        // Where the app looks for a newer filter: your own repository, filled in by the build.
        buildConfigField("String", "FILTER_URL", "\"${System.getenv("FILTER_URL") ?: ""}\"")
    }
    buildFeatures { buildConfig = true }
    buildTypes {
        release { signingConfig = signingConfigs.getByName("debug") } // your own phone only, so no store key
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("com.google.android.material:material:1.12.0")
}
