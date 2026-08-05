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
include(":core:network")
include(":core:permissions")
include(":data")
include(":domain")
include(":feature-connection")
