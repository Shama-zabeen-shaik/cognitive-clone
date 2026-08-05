// Pure Kotlin/JVM module: rolling-window aggregation + the Module 10
// cognitive-feature formulas. No Android dependency needed -- every input
// is a plain timestamped value or a core:model summary snapshot, which
// keeps this trivially unit-testable and independently reviewable (the
// formulas are the part of this app most worth being able to read/test
// without any Android machinery in the way).
plugins {
    alias(libs.plugins.kotlin.jvm)
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    // api: CognitiveFeatureAggregator's public methods accept/return
    // core:model types (summaries in, FeatureWindowScores out) -- callers
    // need those types on their own classpath too.
    api(project(":core:model"))

    testImplementation(libs.junit)
}
