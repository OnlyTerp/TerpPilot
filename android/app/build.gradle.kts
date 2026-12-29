plugins {
    alias(libs.plugins.android)
    alias(libs.plugins.compose)
}

abstract class PreviewNotices : DefaultTask() {
    @get:InputFile abstract val licence: RegularFileProperty
    @get:InputFile abstract val notice: RegularFileProperty
    @get:OutputDirectory abstract val assets: DirectoryProperty

    @TaskAction fun copyNotices() {
        licence.get().asFile.copyTo(assets.file("LICENSE").get().asFile, overwrite = true)
        notice.get().asFile.copyTo(assets.file("android/NOTICE").get().asFile, overwrite = true)
    }
}

val previewNotices = tasks.register<PreviewNotices>("previewNotices") {
    licence.set(rootProject.layout.projectDirectory.file("../LICENSE"))
    notice.set(rootProject.layout.projectDirectory.file("NOTICE"))
}
androidComponents.onVariants { variant ->
    variant.sources.assets?.addGeneratedSourceDirectory(previewNotices, PreviewNotices::assets)
}

abstract class EverydayCases : DefaultTask() {
    @get:InputFile abstract val cases: RegularFileProperty
    @get:OutputDirectory abstract val assets: DirectoryProperty

    @TaskAction fun copyCases() {
        cases.get().asFile.copyTo(assets.file("everyday.json").get().asFile, overwrite = true)
    }
}

androidComponents.onVariants(androidComponents.selector().withBuildType("debug")) { variant ->
    val source = tasks.register<EverydayCases>("everydayCases") {
        cases.set(rootProject.layout.projectDirectory.file("lab/everyday.json"))
    }
    variant.sources.assets?.addGeneratedSourceDirectory(source, EverydayCases::assets)
}

android {
    namespace = "com.onlyterp.terppilot"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.onlyterp.terppilot"
        minSdk = 30
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
    }
    buildFeatures { compose = true; buildConfig = true }
    // Compress DEX in the APK without dropping locales or CPU architectures.
    packaging.dex.useLegacyPackaging = true
    buildTypes {
        debug { applicationIdSuffix = ".debug" }
        release { isMinifyEnabled = true; isShrinkResources = true; proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "keep.pro") }
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    // The libraries bring texts in 80 languages. Only those the app speaks itself are packed, so that no page mixes two.
    androidResources.localeFilters += file("src/main/res").list()!!.map { it.removePrefix("values-") }.filter { it.matches(Regex("[a-z]{2}(-r[A-Z]{2})?")) } + "en"
}

// Some tests read the texts and the code themselves. A change there must run them again.
tasks.withType<Test>().configureEach { inputs.dir("src/main").withPathSensitivity(PathSensitivity.RELATIVE) }

// Draws the real screens on this computer. Only with -Pdraw: otherwise none of it is loaded or built.
if (providers.gradleProperty("draw").isPresent) {
    val phone = configurations.create("phone") { isTransitive = false }
    android {
        testOptions.unitTests.isIncludeAndroidResources = true
        sourceSets.getByName("testDebug").kotlin.directories.add("src/draw/kotlin")
    }
    dependencies {
        testImplementation(libs.robolectric)
        phone(libs.robolectric.android)
    }
    tasks.register("drawing") {
        val words = tasks.named<Test>("testDebugUnitTest").get().classpath
        val android = phone.incoming.files
        val list = layout.buildDirectory.file("draw/classpath.txt")
        inputs.files(words, android)
        outputs.file(list)
        doLast { list.get().asFile.writeText(android.singleFile.parent + "\n" + words.files.filter { it.exists() }.joinToString("\n")) }
    }
}

dependencies {
    implementation(project(":core"))
    implementation(libs.coroutines.android)
    implementation(libs.activity.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    testImplementation(libs.junit)
}
