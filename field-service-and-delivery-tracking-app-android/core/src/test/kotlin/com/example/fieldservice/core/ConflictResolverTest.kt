package com.example.fieldservice.core

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.sync.Change
import com.example.fieldservice.core.sync.ConflictKind
import com.example.fieldservice.core.sync.ConflictResolver
import com.example.fieldservice.core.sync.InMemoryServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class ConflictResolverTest {
    private val base = Job("J1", JobType.DELIVERY, "C", "", LatLng(12.9, 77.6), 0, 1, version = 3,
        updatedAt = 100, assignedTo = "d1")
    private val resolver = ConflictResolver()

    private fun change(op: String, baseVersion: Int = 3, at: Long = 200, status: JobStatus? = null,
                       note: String? = null, proof: ProofOfDelivery? = null) =
        Change(op, "J1", baseVersion, at, "d1", status, note, proof)

    @Test
    fun `edit on the current version applies cleanly`() {
        val r = resolver.merge(base, change("o1", status = JobStatus.EN_ROUTE, note = "gate code 4411"))
        assertNull(r.conflict)
        assertEquals(JobStatus.EN_ROUTE, r.job.status)
        assertEquals("gate code 4411", r.job.notes)
        assertEquals(4, r.job.version)
        assertEquals("d1", r.job.updatedBy)
    }

    @Test
    fun `office cancellation beats a stale driver update`() {
        val server = base.copy(status = JobStatus.CANCELLED, version = 4, updatedAt = 150, updatedBy = "office")
        val r = resolver.merge(server, change("o1", baseVersion = 3, status = JobStatus.EN_ROUTE))
        assertEquals(JobStatus.CANCELLED, r.job.status)
        assertEquals(ConflictKind.STATUS_SUPERSEDED, r.conflict?.kind)
        assertEquals("office", r.job.updatedBy)
    }

    @Test
    fun `completion with proof beats a cancellation that had not reached the driver`() {
        val server = base.copy(status = JobStatus.CANCELLED, version = 4, updatedAt = 150, updatedBy = "office")
        val r = resolver.merge(server, change("o1", status = JobStatus.COMPLETED, proof = ProofOfDelivery("Asha")))
        assertEquals(JobStatus.COMPLETED, r.job.status)
        assertEquals(ConflictKind.COMPLETED_AFTER_CANCEL, r.conflict?.kind)
        // without proof the cancellation stands
        val noProof = resolver.merge(server, change("o2", status = JobStatus.COMPLETED))
        assertEquals(JobStatus.CANCELLED, noProof.job.status)
    }

    @Test
    fun `status further along the workflow wins either way round`() {
        val serverArrived = base.copy(status = JobStatus.ARRIVED, version = 4)
        val late = resolver.merge(serverArrived, change("o1", status = JobStatus.EN_ROUTE))
        assertEquals(JobStatus.ARRIVED, late.job.status)
        assertEquals(ConflictKind.STATUS_MERGED, late.conflict?.kind)

        val serverEnRoute = base.copy(status = JobStatus.EN_ROUTE, version = 4)
        val ahead = resolver.merge(serverEnRoute, change("o2", status = JobStatus.IN_PROGRESS))
        assertEquals(JobStatus.IN_PROGRESS, ahead.job.status)
    }

    @Test
    fun `notes are appended never overwritten and not duplicated`() {
        val server = base.copy(notes = "office: fragile", version = 4)
        val r = resolver.merge(server, change("o1", note = "left with neighbour"))
        assertEquals("office: fragile\nleft with neighbour", r.job.notes)
        assertEquals(r.job.notes, resolver.merge(r.job, change("o2", baseVersion = 5, note = "left with neighbour")).job.notes)
    }

    @Test
    fun `first proof of delivery is kept`() {
        val server = base.copy(proof = ProofOfDelivery("Asha"), version = 4)
        val r = resolver.merge(server, change("o1", proof = ProofOfDelivery("Ravi")))
        assertEquals("Asha", r.job.proof?.receivedBy)
        assertEquals(ConflictKind.PROOF_KEPT, r.conflict?.kind)
    }

    @Test
    fun `server applies a retried upload only once`() {
        val server = InMemoryServer(listOf(base))
        val c = change("o1", note = "rang bell")
        val first = server.push(listOf(c)).single()
        val retry = server.push(listOf(c)).single()
        assertTrue(retry.duplicate)
        assertEquals(first.job.version, server.job("J1").version)
        assertEquals("rang bell", server.job("J1").notes)
    }

    @Test
    fun `offline server throws`() {
        val server = InMemoryServer(listOf(base)).apply { online = false }
        assertThrows(java.io.IOException::class.java) { server.pull("d1", emptyMap()) }
    }
}
