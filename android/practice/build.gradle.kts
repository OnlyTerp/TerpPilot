plugins { alias(libs.plugins.android) }

// Made-up apps to practise on. Never part of a release.
android {
    namespace = "com.onlyterp.practice"
    compileSdk = 36
    defaultConfig { applicationId = "com.onlyterp.practice"; minSdk = 30; targetSdk = 36; versionCode = 1; versionName = "1" }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
