plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.ksp)
    alias(libs.plugins.hilt.android)
}

android {
    namespace = "com.cognitiveclone.phone.data"
    compileSdk = 36

    defaultConfig {
        minSdk = 26
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            isReturnDefaultValues = true
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    // core:database and kotlinx-serialization-json are `api`, not
    // `implementation`: EventQueueRepository's public methods return
    // QueuedEventEntity/EnqueueResult (core:database) and JsonObject
    // (kotlinx.serialization) directly, so downstream modules like
    // `domain` need those types on their own compile classpath too.
    api(project(":core:database"))
    api(libs.kotlinx.serialization.json)
    // api: SessionFeatureAggregatorHolder.current() returns
    // CognitiveFeatureAggregator directly, so downstream modules calling it
    // need core:features types on their own classpath too.
    api(project(":core:features"))

    implementation(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:permissions"))
    implementation(project(":core:common"))

    implementation(libs.androidx.core.ktx)
    implementation(libs.kotlinx.coroutines.core)
    implementation(libs.datastore.preferences)

    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)

    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.androidx.test.core)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.turbine)
    testImplementation(libs.room.testing)
    testImplementation(libs.okhttp)
    testImplementation("com.squareup.okhttp3:mockwebserver:5.4.0")
}
