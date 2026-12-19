package com.example.fieldservice.core.sync

import com.example.fieldservice.core.model.Job
import java.io.IOException

data class PushResult(val opId: String, val job: Job, val conflict: Conflict?, val duplicate: Boolean)

/** What the app talks to through [SyncApi]. */
interface SyncApi {
    @Throws(IOException::class)
    fun push(changes: List<Change>): List<PushResult>

    /** Jobs changed after [sinceVersion] (server versions grow monotonically per job). */
    @Throws(IOException::class)
    fun pull(assignedTo: String, sinceVersion: Map<String, Int>): List<Job>
}

/**
 * Reference server used by the tests and the simulation: applies changes with
 * [ConflictResolver], remembers op ids so retries are harmless, and can be told
 * to drop the connection to imitate a dead zone.
 */
class InMemoryServer(jobs: List<Job>, private val resolver: ConflictResolver = ConflictResolver()) : SyncApi {
    private val jobs = jobs.associateBy { it.id }.toMutableMap()
    private val applied = HashMap<String, PushResult>()
    val conflicts = mutableListOf<Conflict>()

    /** When false every call throws, like a phone with no signal. */
    var online = true

    fun job(id: String): Job = jobs.getValue(id)

    /** An office-side edit (dispatcher cancels or reassigns a job). */
    fun officeEdit(id: String, at: Long, edit: (Job) -> Job) {
        val j = jobs.getValue(id)
        jobs[id] = edit(j).copy(version = j.version + 1, updatedAt = at, updatedBy = "office")
    }

    override fun push(changes: List<Change>): List<PushResult> {
        if (!online) throw IOException("no connection")
        return changes.map { c ->
            applied[c.opId]?.let { return@map it.copy(duplicate = true, job = jobs.getValue(c.jobId)) }
            val merged = resolver.merge(jobs.getValue(c.jobId), c)
            jobs[c.jobId] = merged.job
            merged.conflict?.let(conflicts::add)
            PushResult(c.opId, merged.job, merged.conflict, duplicate = false).also { applied[c.opId] = it }
        }
    }

    override fun pull(assignedTo: String, sinceVersion: Map<String, Int>): List<Job> {
        if (!online) throw IOException("no connection")
        return jobs.values.filter { it.assignedTo == assignedTo && it.version > (sinceVersion[it.id] ?: -1) }
            .sortedBy { it.id }
    }
}
