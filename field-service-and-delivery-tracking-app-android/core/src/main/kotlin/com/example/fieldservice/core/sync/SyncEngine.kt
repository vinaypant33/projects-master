package com.example.fieldservice.core.sync

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.workflow.StatusWorkflow
import com.example.fieldservice.core.workflow.TransitionRequest
import com.example.fieldservice.core.workflow.TransitionResult
import java.io.IOException

/**
 * What the phone keeps on disk. In the app this is Room (JobEntity and
 * OutboxEntity); here it is in memory so the rules can be tested on the JVM.
 */
open class LocalStore {
    val jobs: MutableMap<String, Job> = LinkedHashMap()
    val outbox: MutableList<Change> = ArrayList()
}

data class SyncReport(
    val pushed: Int,
    val duplicates: Int,
    val conflicts: List<Conflict>,
    val pulled: Int,
    val pending: Int,
    val error: String? = null,
) {
    val ok: Boolean get() = error == null
}

/**
 * Offline-first sync. Every edit is applied to the local copy at once (the
 * driver never waits for signal) and queued in the outbox. [sync] uploads the
 * outbox in order, then downloads anything the office changed. If the
 * connection drops, nothing is lost: the outbox simply stays queued.
 *
 * Each queued change records the server version it expects to land on (the
 * local version plus the edits queued before it), so two quick edits by the
 * same driver are not mistaken for a conflict, while an office edit in between
 * still is.
 */
class SyncEngine(
    private val store: LocalStore,
    private val api: SyncApi,
    private val driverId: String,
    private val workflow: StatusWorkflow = StatusWorkflow(),
    private val resolver: ConflictResolver = ConflictResolver(workflow),
    private val newOpId: () -> String = { java.util.UUID.randomUUID().toString() },
    private val batchSize: Int = 25,
) {
    fun job(id: String): Job = store.jobs.getValue(id)

    fun pendingFor(jobId: String): List<Change> = store.outbox.filter { it.jobId == jobId }

    /** Applies a status change locally (with all workflow checks) and queues it. */
    fun transition(jobId: String, request: TransitionRequest): TransitionResult {
        val result = workflow.transition(job(jobId), request)
        if (result is TransitionResult.Accepted) {
            store.jobs[jobId] = result.job
            enqueue(Change(newOpId(), jobId, expectedVersion(jobId), request.at, request.by,
                status = request.to, proof = request.proof, failureReason = result.job.failureReason,
                noteAppend = request.note.takeIf { it.isNotBlank() }))
        }
        return result
    }

    fun addNote(jobId: String, text: String, at: Long) {
        require(text.isNotBlank())
        val j = job(jobId)
        store.jobs[jobId] = j.copy(notes = if (j.notes.isBlank()) text else j.notes + "\n" + text)
        enqueue(Change(newOpId(), jobId, expectedVersion(jobId), at, driverId, noteAppend = text))
    }

    fun sync(): SyncReport {
        var pushed = 0
        var duplicates = 0
        val conflicts = mutableListOf<Conflict>()
        var pulled = 0
        try {
            while (store.outbox.isNotEmpty()) {
                val batch = store.outbox.take(batchSize)
                val results = api.push(batch)
                for (r in results) {
                    store.outbox.removeAll { it.opId == r.opId }
                    if (r.duplicate) duplicates++ else pushed++
                    r.conflict?.let(conflicts::add)
                    rebase(r.job)
                }
            }
            val known = store.jobs.mapValues { it.value.version }
            for (serverJob in api.pull(driverId, known)) {
                pulled++
                rebase(serverJob)
            }
        } catch (e: IOException) {
            return SyncReport(pushed, duplicates, conflicts, pulled, store.outbox.size, e.message ?: "network error")
        }
        return SyncReport(pushed, duplicates, conflicts, pulled, store.outbox.size)
    }

    private fun enqueue(change: Change) {
        store.outbox.add(change)
    }

    /** Version the server will be at when this job's next queued change arrives. */
    private fun expectedVersion(jobId: String): Int = job(jobId).version + pendingFor(jobId).size

    /**
     * Takes the server's copy as the new base and replays edits still waiting in
     * the outbox on top of it, so the screen keeps showing the driver's latest work.
     */
    private fun rebase(server: Job) {
        val pending = pendingFor(server.id)
        var view = server
        pending.forEachIndexed { i, c ->
            val replay = resolver.merge(view.copy(version = server.version + i), c.copy(baseVersion = server.version + i))
            view = replay.job
        }
        store.jobs[server.id] = view.copy(version = server.version)
        // re-number the queue against the new base
        var n = 0
        store.outbox.replaceAll { c -> if (c.jobId == server.id) c.copy(baseVersion = server.version + n++) else c }
    }
}
