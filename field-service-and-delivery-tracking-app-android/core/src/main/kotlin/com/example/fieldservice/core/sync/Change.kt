package com.example.fieldservice.core.sync

import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.ProofOfDelivery

/**
 * One edit made on the phone, queued in the outbox until the server accepts it.
 * [opId] is unique per edit so a retried upload is applied only once.
 * [baseVersion] is the server version the phone had when the edit was made.
 */
data class Change(
    val opId: String,
    val jobId: String,
    val baseVersion: Int,
    val at: Long,
    val by: String,
    val status: JobStatus? = null,
    val noteAppend: String? = null,
    val proof: ProofOfDelivery? = null,
    val failureReason: String? = null,
)

enum class ConflictKind {
    /** The office closed the job (e.g. cancelled) while the driver's update was in flight; office wins. */
    STATUS_SUPERSEDED,

    /**
     * The driver completed the job (with proof) before an office cancellation
     * reached the phone. The delivery happened, so COMPLETED is kept and the
     * office is told.
     */
    COMPLETED_AFTER_CANCEL,

    /** Both sides moved the status; the one further along the workflow was kept. */
    STATUS_MERGED,

    /** Both sides attached proof; the first one stays. */
    PROOF_KEPT,
}

data class Conflict(val jobId: String, val opId: String, val kind: ConflictKind, val detail: String)
