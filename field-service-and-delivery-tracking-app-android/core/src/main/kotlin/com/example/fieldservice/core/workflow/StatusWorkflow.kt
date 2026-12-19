package com.example.fieldservice.core.workflow

import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobStatus.ARRIVED
import com.example.fieldservice.core.model.JobStatus.ASSIGNED
import com.example.fieldservice.core.model.JobStatus.CANCELLED
import com.example.fieldservice.core.model.JobStatus.COMPLETED
import com.example.fieldservice.core.model.JobStatus.EN_ROUTE
import com.example.fieldservice.core.model.JobStatus.FAILED
import com.example.fieldservice.core.model.JobStatus.IN_PROGRESS
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery

enum class FailureReason { CUSTOMER_ABSENT, ADDRESS_NOT_FOUND, REFUSED, DAMAGED, ACCESS_DENIED, OTHER }

data class TransitionRequest(
    val to: JobStatus,
    val at: Long,
    val by: String,
    val location: LatLng? = null,
    val failureReason: FailureReason? = null,
    val proof: ProofOfDelivery? = null,
    val note: String = "",
    /** The driver confirmed arrival although GPS puts them outside the site radius. */
    val overrideGeofence: Boolean = false,
)

/** An entry in the job's audit trail. */
data class StatusEvent(
    val jobId: String,
    val from: JobStatus,
    val to: JobStatus,
    val at: Long,
    val by: String,
    val location: LatLng?,
    val distanceFromSiteM: Double?,
    val manualOverride: Boolean,
    val detail: String,
)

sealed interface TransitionResult {
    data class Accepted(val job: Job, val event: StatusEvent) : TransitionResult
    data class Rejected(val reason: String) : TransitionResult
}

/**
 * The delivery status workflow:
 *
 * ```
 * ASSIGNED -> EN_ROUTE -> ARRIVED -> IN_PROGRESS -> COMPLETED
 *     |          |  ^        |            |
 *     |          |  '--------'(no)        '------> FAILED
 *     '----------'---> CANCELLED      ARRIVED/EN_ROUTE -> FAILED
 * ```
 * Arrival is checked against the site location; completion needs proof;
 * failure needs a reason. COMPLETED, FAILED and CANCELLED are final.
 */
class StatusWorkflow(
    /** Arrival is accepted within this distance of the site. */
    val arrivalRadiusM: Double = 150.0,
) {
    private val next: Map<JobStatus, Set<JobStatus>> = mapOf(
        ASSIGNED to setOf(EN_ROUTE, CANCELLED),
        EN_ROUTE to setOf(ARRIVED, ASSIGNED, FAILED, CANCELLED),
        ARRIVED to setOf(IN_PROGRESS, FAILED),
        IN_PROGRESS to setOf(COMPLETED, FAILED),
        COMPLETED to emptySet(),
        FAILED to emptySet(),
        CANCELLED to emptySet(),
    )

    fun allowedNext(status: JobStatus): Set<JobStatus> = next.getValue(status)

    /** How far along the workflow a status is; used to settle sync conflicts. */
    fun progress(status: JobStatus): Int = when (status) {
        ASSIGNED -> 0
        EN_ROUTE -> 1
        ARRIVED -> 2
        IN_PROGRESS -> 3
        COMPLETED, FAILED, CANCELLED -> 4
    }

    fun transition(job: Job, request: TransitionRequest): TransitionResult {
        val to = request.to
        if (to !in allowedNext(job.status)) {
            return TransitionResult.Rejected("cannot go from ${job.status} to $to")
        }

        val distance = request.location?.let { Geo.distanceM(it, job.location) }
        var override = false
        var detail = request.note
        when (to) {
            ARRIVED -> {
                if (distance == null && !request.overrideGeofence) {
                    return TransitionResult.Rejected("arrival needs a location fix")
                }
                if (distance != null && distance > arrivalRadiusM) {
                    if (!request.overrideGeofence) {
                        return TransitionResult.Rejected(
                            "you are ${distance.toInt()} m from the site; arrival needs to be within ${arrivalRadiusM.toInt()} m",
                        )
                    }
                    override = true
                } else if (distance == null) {
                    override = true
                }
            }
            COMPLETED -> if (request.proof == null) {
                return TransitionResult.Rejected("completion needs proof of delivery")
            }
            FAILED -> {
                val reason = request.failureReason ?: return TransitionResult.Rejected("a failed job needs a reason")
                if (reason == FailureReason.OTHER && request.note.isBlank()) {
                    return TransitionResult.Rejected("describe the reason when choosing OTHER")
                }
                detail = listOf(reason.name, request.note).filter { it.isNotBlank() }.joinToString(": ")
            }
            else -> Unit
        }

        val updated = job.copy(
            status = to,
            proof = request.proof ?: job.proof,
            failureReason = if (to == FAILED) detail else job.failureReason,
            updatedAt = request.at,
            updatedBy = request.by,
        )
        val event = StatusEvent(job.id, job.status, to, request.at, request.by, request.location, distance, override, detail)
        return TransitionResult.Accepted(updated, event)
    }
}
