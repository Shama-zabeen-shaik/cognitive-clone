pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "cognitive-clone-phone"

include(":app")
include(":core:common")
include(":core:model")
include(":core:database")
include(":core:features")
include(":core:network")
include(":core:permissions")
include(":core:sensing-behavior")
include(":core:sensing-environment")
include(":data")
include(":domain")
include(":feature-connection")
// TEMP: re-enabled once these modules exist on disk (background work in progress)
// include(":feature-onboarding")
// include(":feature-context")
// include(":feature-checkin")
// include(":feature-intervention")
// include(":feature-diagnostics")
// include(":feature-settings")
