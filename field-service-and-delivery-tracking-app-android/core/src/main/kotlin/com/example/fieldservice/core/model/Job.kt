package com.example.fieldservice.core.model

/** A point on the map in decimal degrees. */
data class LatLng(val lat: Double, val lng: Double) {
    init {
        require(lat in -90.0..90.0 && lng in -180.0..180.0) { "invalid coordinate $lat,$lng" }
    }
}

enum class JobStatus {
    ASSIGNED,
    EN_ROUTE,
    ARRIVED,
    IN_PROGRESS,
    COMPLETED,
    FAILED,
    CANCELLED;

    val isTerminal: Boolean get() = this == COMPLETED || this == FAILED || this == CANCELLED
}

enum class JobType { DELIVERY, PICKUP, INSTALLATION, REPAIR }

/** Proof captured at the door before a job can be completed. */
data class ProofOfDelivery(
    val receivedBy: String,
    val photoCount: Int = 0,
    val note: String = "",
) {
    init {
        require(receivedBy.isNotBlank()) { "proof of delivery needs the name of who received it" }
        require(photoCount >= 0)
    }
}

/**
 * One stop for a field technician or driver. Times are epoch milliseconds (UTC).
 * [version] is the server's version of the record; local edits carry the version
 * they were based on so the sync engine can detect conflicts.
 */
data class Job(
    val id: String,
    val type: JobType,
    val customer: String,
    val address: String,
    val location: LatLng,
    val windowStart: Long,
    val windowEnd: Long,
    val serviceMinutes: Int = 10,
    val status: JobStatus = JobStatus.ASSIGNED,
    val assignedTo: String = "",
    val notes: String = "",
    val failureReason: String? = null,
    val proof: ProofOfDelivery? = null,
    val version: Int = 0,
    val updatedAt: Long = 0,
    val updatedBy: String = "",
) {
    init {
        require(windowEnd >= windowStart) { "time window ends before it starts" }
        require(serviceMinutes >= 0)
    }
}
