// Plain Kotlin/JVM module with the app's business rules (no Android imports),
// so it builds and tests on any JDK. The Android app includes it as a
// composite build (see ../settings.gradle.kts).
buildscript {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
    dependencies {
        classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.0.21")
    }
    // Lets the build resolve from an incomplete offline cache (it was developed
    // with --offline); harmless when online.
    configurations.classpath {
        resolutionStrategy.force("com.google.code.gson:gson:2.11.0")
        exclude(group = "com.google.errorprone")
    }
}

apply(plugin = "org.jetbrains.kotlin.jvm")
apply(plugin = "application")

group = "com.example.fieldservice"
version = "1.0.0"

repositories {
    google()
    mavenCentral()
}

dependencies {
    "testImplementation"("junit:junit:4.13.2")
}

configure<JavaApplication> {
    mainClass.set("com.example.fieldservice.core.sim.DaySimulationKt")
}

tasks.withType<Test> {
    testLogging {
        events("failed")
        showStandardStreams = false
    }
}
