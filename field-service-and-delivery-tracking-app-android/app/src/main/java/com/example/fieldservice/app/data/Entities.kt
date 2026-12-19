// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import com.example.fieldservice.core.geo.Fix
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.sync.Change

/** Local copy of a job, as last merged from the server plus any queued edits. */
@Entity(tableName = "jobs", indices = [Index("assignedTo"), Index("status")])
data class JobEntity(
    @PrimaryKey val id: String,
    val type: JobType,
    val customer: String,
    val address: String,
    val lat: Double,
    val lng: Double,
    val windowStart: Long,
    val windowEnd: Long,
    val serviceMinutes: Int,
    val status: JobStatus,
    val assignedTo: String,
    val notes: String,
    val failureReason: String?,
    val proofReceivedBy: String?,
    val proofPhotoCount: Int,
    val proofNote: String,
    val version: Int,
    val updatedAt: Long,
    val updatedBy: String,
) {
    fun toModel() = Job(
        id, type, customer, address, LatLng(lat, lng), windowStart, windowEnd, serviceMinutes, status,
        assignedTo, notes, failureReason,
        proofReceivedBy?.let { ProofOfDelivery(it, proofPhotoCount, proofNote) },
        version, updatedAt, updatedBy,
    )

    companion object {
        fun from(j: Job) = JobEntity(
            j.id, j.type, j.customer, j.address, j.location.lat, j.location.lng, j.windowStart, j.windowEnd,
            j.serviceMinutes, j.status, j.assignedTo, j.notes, j.failureReason, j.proof?.receivedBy,
            j.proof?.photoCount ?: 0, j.proof?.note ?: "", j.version, j.updatedAt, j.updatedBy,
        )
    }
}

/** An edit waiting to be uploaded. [seq] keeps upload order. */
@Entity(tableName = "outbox", indices = [Index("jobId"), Index(value = ["opId"], unique = true)])
data class OutboxEntity(
    @PrimaryKey(autoGenerate = true) val seq: Long = 0,
    val opId: String,
    val jobId: String,
    val baseVersion: Int,
    val at: Long,
    val by: String,
    val status: JobStatus?,
    val noteAppend: String?,
    val proofReceivedBy: String?,
    val proofPhotoCount: Int,
    val failureReason: String?,
) {
    fun toModel() = Change(
        opId, jobId, baseVersion, at, by, status, noteAppend,
        proofReceivedBy?.let { ProofOfDelivery(it, proofPhotoCount) }, failureReason,
    )

    companion object {
        fun from(c: Change) = OutboxEntity(
            opId = c.opId, jobId = c.jobId, baseVersion = c.baseVersion, at = c.at, by = c.by, status = c.status,
            noteAppend = c.noteAppend, proofReceivedBy = c.proof?.receivedBy, proofPhotoCount = c.proof?.photoCount ?: 0,
            failureReason = c.failureReason,
        )
    }
}

/** A GPS breadcrumb recorded by the tracking service; uploaded in simplified form. */
@Entity(tableName = "fixes", indices = [Index("time")])
data class FixEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val lat: Double,
    val lng: Double,
    val time: Long,
    val accuracyM: Float,
    val uploaded: Boolean = false,
) {
    fun toModel() = Fix(LatLng(lat, lng), time, accuracyM)
}
