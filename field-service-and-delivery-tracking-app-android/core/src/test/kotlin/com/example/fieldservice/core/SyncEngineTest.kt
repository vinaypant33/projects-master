package com.example.fieldservice.core

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.sync.ConflictKind
import com.example.fieldservice.core.sync.InMemoryServer
import com.example.fieldservice.core.sync.LocalStore
import com.example.fieldservice.core.sync.SyncEngine
import com.example.fieldservice.core.workflow.TransitionRequest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncEngineTest {
    private val site = LatLng(12.93, 77.62)
    private val jobs = (1..3).map {
        Job("J$it", JobType.DELIVERY, "C$it", "", site, 0, 10_000_000, assignedTo = "d1", version = 1)
    }

    private fun setup(): Triple<InMemoryServer, LocalStore, SyncEngine> {
        val server = InMemoryServer(jobs)
        val store = LocalStore()
        var n = 0
        val engine = SyncEngine(store, server, "d1", newOpId = { "op${++n}" })
        assertTrue(engine.sync().ok) // first download
        return Triple(server, store, engine)
    }

    private fun req(to: JobStatus, at: Long, proof: ProofOfDelivery? = null) =
        TransitionRequest(to, at, "d1", site, proof = proof)

    @Test
    fun `first sync downloads the driver's jobs`() {
        val (_, store, _) = setup()
        assertEquals(setOf("J1", "J2", "J3"), store.jobs.keys)
    }

    @Test
    fun `work done offline is kept and uploaded later without false conflicts`() {
        val (server, store, engine) = setup()
        server.online = false
        engine.transition("J1", req(JobStatus.EN_ROUTE, 10))
        engine.transition("J1", req(JobStatus.ARRIVED, 20))
        engine.transition("J1", req(JobStatus.IN_PROGRESS, 30))
        engine.addNote("J1", "dog in yard", 31)
        engine.transition("J1", req(JobStatus.COMPLETED, 40, ProofOfDelivery("Meena")))

        val offline = engine.sync()
        assertFalse(offline.ok)
        assertEquals(5, offline.pending)
        assertEquals(JobStatus.COMPLETED, engine.job("J1").status) // the driver still sees their work

        server.online = true
        val report = engine.sync()
        assertTrue(report.ok)
        assertEquals(5, report.pushed)
        assertTrue(report.conflicts.isEmpty())
        assertEquals(0, store.outbox.size)
        assertEquals(JobStatus.COMPLETED, server.job("J1").status)
        assertEquals("dog in yard", server.job("J1").notes)
        assertEquals(6, server.job("J1").version)
        assertEquals(server.job("J1"), engine.job("J1"))
    }

    @Test
    fun `office cancellation while driver is offline wins and the driver sees it`() {
        val (server, _, engine) = setup()
        server.online = false
        engine.transition("J2", req(JobStatus.EN_ROUTE, 10))
        server.officeEdit("J2", 15) { it.copy(status = JobStatus.CANCELLED) }
        server.online = true
        val report = engine.sync()
        assertEquals(ConflictKind.STATUS_SUPERSEDED, report.conflicts.single().kind)
        assertEquals(JobStatus.CANCELLED, engine.job("J2").status)
    }

    @Test
    fun `office note is merged with queued driver work on pull`() {
        val (server, _, engine) = setup()
        server.officeEdit("J3", 5) { it.copy(notes = "call before arriving") }
        server.online = false
        engine.transition("J3", req(JobStatus.EN_ROUTE, 10))
        server.online = true
        engine.sync()
        val j = engine.job("J3")
        assertEquals(JobStatus.EN_ROUTE, j.status)
        assertEquals("call before arriving", j.notes)
        assertEquals(server.job("J3"), j)
    }

    @Test
    fun `a connection that drops mid-upload loses nothing and duplicates nothing`() {
        val (server, store, engine) = setup()
        engine.transition("J1", req(JobStatus.EN_ROUTE, 10))
        engine.transition("J2", req(JobStatus.EN_ROUTE, 11))
        // the server receives the batch but the reply is lost
        server.push(store.outbox.toList())
        val report = engine.sync()
        assertEquals(2, report.duplicates)
        assertEquals(0, report.pushed)
        assertEquals(2, server.job("J1").version)
    }

    @Test
    fun `rejected transitions are not queued`() {
        val (_, store, engine) = setup()
        engine.transition("J1", req(JobStatus.COMPLETED, 10))
        assertTrue(store.outbox.isEmpty())
    }
}
