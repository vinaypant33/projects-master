// NOT BUILT LOCALLY: the Android app needs AndroidX, Room, WorkManager and Google
// Play services artifacts that were not available offline on the machine this
// was written on. The `core` module (all the business rules) is built and
// tested on its own:  ./gradlew -p core test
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

rootProject.name = "FieldServiceTracker"

// core is a standalone Kotlin/JVM build; this substitutes it for
// com.example.fieldservice:fieldservice-core in the app's dependencies
includeBuild("core")
include(":app")
