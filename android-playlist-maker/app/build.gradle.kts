plugins {
    id("com.android.application")
}

android {
    namespace = "pl.kondar.mp3playlistmaker"
    compileSdk = 35

    defaultConfig {
        applicationId = "pl.kondar.mp3playlistmaker"
        minSdk = 23
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
    }
}

dependencies {
    implementation("androidx.documentfile:documentfile:1.0.1")
}
