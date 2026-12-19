// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app

import android.app.Application
import com.example.fieldservice.app.sync.SyncWorker

/** Holds the app-wide singletons; a DI framework would replace this in a larger app. */
class FieldServiceApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        SyncWorker.schedulePeriodic(this)
    }
}
