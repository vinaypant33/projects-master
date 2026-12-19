// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.data

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.sync.LocalStore
import com.example.fieldservice.core.sync.SyncApi
import com.example.fieldservice.core.sync.SyncEngine
import com.example.fieldservice.core.sync.SyncReport
import com.example.fieldservice.core.workflow.StatusWorkflow
import com.example.fieldservice.core.workflow.TransitionRequest
import com.example.fieldservice.core.workflow.TransitionResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import androidx.room.withTransaction

/**
 * The app's single source of truth. Screens observe Room; every write goes
 * through the core [SyncEngine] (the same code the JVM tests exercise), run on
 * a snapshot of the Room tables and written back in one transaction.
 */
class JobRepository(
    private val db: AppDatabase,
    private val api: SyncApi,
    private val driverId: String,
    private val workflow: StatusWorkflow = StatusWorkflow(),
) {
    private val lock = Mutex()

    fun jobs(): Flow<List<Job>> = db.jobs().observeForDriver(driverId).map { rows -> rows.map { it.toModel() } }

    fun job(id: String): Flow<Job?> = db.jobs().observe(id).map { it?.toModel() }

    fun pendingUploads(): Flow<Int> = db.outbox().observeCount()

    fun allowedNext(job: Job) = workflow.allowedNext(job.status)

    suspend fun transition(jobId: String, request: TransitionRequest): TransitionResult =
        withEngine { it.transition(jobId, request) }

    suspend fun addNote(jobId: String, text: String, at: Long) = withEngine { it.addNote(jobId, text, at) }

    /** Called by [com.example.fieldservice.app.sync.SyncWorker]; network calls happen on IO. */
    suspend fun sync(): SyncReport = withEngine { it.sync() }

    private suspend fun <T> withEngine(block: (SyncEngine) -> T): T = withContext(Dispatchers.IO) {
        lock.withLock {
            val store = LocalStore().apply {
                db.jobs().all().forEach { jobs[it.id] = it.toModel() }
                outbox.addAll(db.outbox().all().map { it.toModel() })
            }
            val result = block(SyncEngine(store, api, driverId, workflow))
            db.withTransaction {
                db.jobs().upsert(store.jobs.values.map(JobEntity::from))
                db.outbox().replaceAll(store.outbox.map(OutboxEntity::from))
            }
            result
        }
    }
}
