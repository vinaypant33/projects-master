// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app

import android.content.Context
import com.example.fieldservice.app.data.AppDatabase
import com.example.fieldservice.app.data.JobRepository
import com.example.fieldservice.app.sync.HttpSyncApi
import com.example.fieldservice.app.sync.SyncWorker

/** Manual dependency wiring. */
class AppContainer(val context: Context) {
    /** Signed-in driver; a real app takes this from the login session. */
    val driverId: String = "driver-1"

    val db: AppDatabase by lazy { AppDatabase.create(context) }

    private val api by lazy { HttpSyncApi(BuildConfig.SYNC_BASE_URL) { "session-token" } }

    val jobs: JobRepository by lazy { JobRepository(db, api, driverId) }

    fun requestSync() = SyncWorker.syncSoon(context)
}
