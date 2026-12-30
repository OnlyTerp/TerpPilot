plugins { alias(libs.plugins.android) }

dependencies { debugImplementation(project(":core")) }

abstract class PreviewNotices : DefaultTask() {
    @get:InputFiles abstract val notices: ConfigurableFileCollection
    @get:OutputDirectory abstract val assets: DirectoryProperty

    @TaskAction fun copyNotices() {
        for (notice in notices) notice.copyTo(assets.file(notice.name).get().asFile, overwrite = true)
    }
}

androidComponents.onVariants { variant ->
    val task = tasks.register<PreviewNotices>("${variant.name}Notices") {
        notices.from(rootProject.file("../LICENSE"), rootProject.file("NOTICE"))
    }
    variant.sources.assets?.addGeneratedSourceDirectory(task, PreviewNotices::assets)
}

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
