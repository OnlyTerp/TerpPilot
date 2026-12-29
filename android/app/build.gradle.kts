plugins { alias(libs.plugins.android) }

android {
    namespace = "io.github.gibilator.terppilot"
    compileSdk = 36
    defaultConfig {
        applicationId = "io.github.gibilator.terppilot.preview"
        minSdk = 30
        targetSdk = 36
        versionCode = 1
        versionName = "0.1-preview"
    }
    buildTypes {
        debug { applicationIdSuffix = ".debug" }
    }
}
