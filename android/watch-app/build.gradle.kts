plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
}

val syncDesktopNoriSprite by tasks.registering(Copy::class) {
    description = "Copies the dashboard's canonical Nori sprite into the watch app."
    from(rootProject.file("../apps/seventh-sense-experience/public/pip-sprite.png"))
    into(layout.buildDirectory.dir("generated/nori-sprite/res/drawable-nodpi"))
    rename { "nori_desktop_sprite.png" }
}

android {
    namespace = "com.cognitiveclone.watch"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.cognitiveclone.watch"
        minSdk = 30
        targetSdk = 36
        versionCode = 8
        versionName = "0.4.3"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        buildConfig = true
    }

    sourceSets.getByName("main").res.srcDir(layout.buildDirectory.dir("generated/nori-sprite/res"))
}

tasks.matching { it.name == "preBuild" }.configureEach {
    dependsOn(syncDesktopNoriSprite)
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.okhttp)
    implementation(files("libs/samsung-health-sensor-api-1.4.1.aar"))
    testImplementation(libs.junit)
}
