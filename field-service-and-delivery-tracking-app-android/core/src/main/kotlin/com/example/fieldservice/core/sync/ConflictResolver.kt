package com.example.fieldservice.core.sync

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.workflow.StatusWorkflow

data class MergeResult(val job: Job, val conflict: Conflict?)

/**
 * Field-level merge of a phone edit into the server copy of a job.
 *
 * - No concurrent edit (base version == server version): the edit applies as is.
 * - Status, when both changed it: a final status set by the office is kept,
 *   except that a completion with proof beats a cancellation (the goods were
 *   delivered before the phone heard about it); otherwise the status further along
 *   the workflow wins, so a late-arriving "EN_ROUTE" never undoes "ARRIVED".
 *   Ties go to the later timestamp.
 * - Notes are append-only: both sides' text is kept, never overwritten.
 * - Proof of delivery: the first proof recorded stays.
 * Every accepted edit bumps the server version.
 */
class ConflictResolver(private val workflow: StatusWorkflow = StatusWorkflow()) {

    fun merge(server: Job, change: Change): MergeResult {
        require(server.id == change.jobId) { "change for ${change.jobId} applied to ${server.id}" }
        val concurrent = change.baseVersion != server.version
        var conflict: Conflict? = null

        val status = when {
            change.status == null || change.status == server.status -> server.status
            !concurrent -> change.status
            server.status == JobStatus.CANCELLED && change.status == JobStatus.COMPLETED && change.proof != null -> {
                conflict = Conflict(server.id, change.opId, ConflictKind.COMPLETED_AFTER_CANCEL,
                    "delivered by ${change.by} before the cancellation reached the phone; kept COMPLETED")
                change.status
            }
            server.status.isTerminal && change.status != server.status -> {
                conflict = Conflict(server.id, change.opId, ConflictKind.STATUS_SUPERSEDED,
                    "kept ${server.status}; phone sent ${change.status}")
                server.status
            }
            else -> {
                val serverRank = workflow.progress(server.status)
                val phoneRank = workflow.progress(change.status)
                val winner = when {
                    phoneRank > serverRank -> change.status
                    phoneRank < serverRank -> server.status
                    change.at >= server.updatedAt -> change.status
                    else -> server.status
                }
                conflict = Conflict(server.id, change.opId, ConflictKind.STATUS_MERGED,
                    "server ${server.status}, phone ${change.status}: kept $winner")
                winner
            }
        }

        val proof = when {
            change.proof == null -> server.proof
            server.proof == null -> change.proof
            else -> {
                if (server.proof != change.proof) {
                    conflict = conflict ?: Conflict(server.id, change.opId, ConflictKind.PROOF_KEPT,
                        "kept proof from ${server.proof.receivedBy}")
                }
                server.proof
            }
        }

        val notes = change.noteAppend?.takeIf { it.isNotBlank() && !server.notes.contains(it) }
            ?.let { if (server.notes.isBlank()) it else server.notes + "\n" + it } ?: server.notes

        val phoneWonStatus = status == change.status && status != server.status
        val merged = server.copy(
            status = status,
            proof = proof,
            notes = notes,
            failureReason = if (phoneWonStatus) change.failureReason ?: server.failureReason else server.failureReason,
            version = server.version + 1,
            updatedAt = maxOf(server.updatedAt, change.at),
            updatedBy = if (phoneWonStatus || !concurrent) change.by else server.updatedBy,
        )
        return MergeResult(merged, conflict)
    }
}
