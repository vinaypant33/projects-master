package com.example.fieldservice.core

import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.workflow.FailureReason
import com.example.fieldservice.core.workflow.StatusWorkflow
import com.example.fieldservice.core.workflow.TransitionRequest
import com.example.fieldservice.core.workflow.TransitionResult
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StatusWorkflowTest {
    private val site = LatLng(12.9352, 77.6245)
    private val job = Job("J1", JobType.DELIVERY, "Customer", "1 Main Rd", site, 0, 3_600_000)
    private val wf = StatusWorkflow()

    private fun go(j: Job, to: JobStatus, at: LatLng? = site, reason: FailureReason? = null,
                   proof: ProofOfDelivery? = null, override: Boolean = false, note: String = "") =
        wf.transition(j, TransitionRequest(to, 1_000, "driver-7", at, reason, proof, note, override))

    private fun TransitionResult.ok(): Job = (this as TransitionResult.Accepted).job
    private fun TransitionResult.why(): String = (this as TransitionResult.Rejected).reason

    @Test
    fun `happy path to completed`() {
        val done = go(go(go(go(job, JobStatus.EN_ROUTE).ok(), JobStatus.ARRIVED).ok(), JobStatus.IN_PROGRESS).ok(),
            JobStatus.COMPLETED, proof = ProofOfDelivery("Reception")).ok()
        assertEquals(JobStatus.COMPLETED, done.status)
        assertEquals("Reception", done.proof?.receivedBy)
        assertEquals("driver-7", done.updatedBy)
        assertTrue(wf.allowedNext(done.status).isEmpty())
    }

    @Test
    fun `skipping steps is rejected`() {
        assertEquals("cannot go from ASSIGNED to COMPLETED",
            go(job, JobStatus.COMPLETED, proof = ProofOfDelivery("x")).why())
    }

    @Test
    fun `arrival must be inside the geofence unless overridden`() {
        val enRoute = go(job, JobStatus.EN_ROUTE).ok()
        val near = Geo.offset(site, 120.0, 45.0)
        val far = Geo.offset(site, 400.0, 45.0)
        assertTrue(go(enRoute, JobStatus.ARRIVED, at = near) is TransitionResult.Accepted)
        assertTrue(go(enRoute, JobStatus.ARRIVED, at = far).why().matches(Regex("you are (399|400) m from the site.*")))
        val forced = go(enRoute, JobStatus.ARRIVED, at = far, override = true) as TransitionResult.Accepted
        assertTrue(forced.event.manualOverride)
        assertEquals(400.0, forced.event.distanceFromSiteM!!, 1.0)
        assertEquals("arrival needs a location fix", go(enRoute, JobStatus.ARRIVED, at = null).why())
    }

    @Test
    fun `completion needs proof and failure needs a reason`() {
        val working = go(go(go(job, JobStatus.EN_ROUTE).ok(), JobStatus.ARRIVED).ok(), JobStatus.IN_PROGRESS).ok()
        assertEquals("completion needs proof of delivery", go(working, JobStatus.COMPLETED).why())
        assertEquals("a failed job needs a reason", go(working, JobStatus.FAILED).why())
        assertEquals("describe the reason when choosing OTHER", go(working, JobStatus.FAILED, reason = FailureReason.OTHER).why())
        val failed = go(working, JobStatus.FAILED, reason = FailureReason.CUSTOMER_ABSENT, note = "called twice").ok()
        assertEquals("CUSTOMER_ABSENT: called twice", failed.failureReason)
    }

    @Test
    fun `driver can turn back from en route but not from arrived`() {
        val enRoute = go(job, JobStatus.EN_ROUTE).ok()
        assertEquals(JobStatus.ASSIGNED, go(enRoute, JobStatus.ASSIGNED).ok().status)
        val arrived = go(enRoute, JobStatus.ARRIVED).ok()
        assertTrue(go(arrived, JobStatus.ASSIGNED) is TransitionResult.Rejected)
    }

    @Test
    fun `terminal statuses share the top progress rank`() {
        assertEquals(4, wf.progress(JobStatus.CANCELLED))
        assertTrue(wf.progress(JobStatus.ARRIVED) > wf.progress(JobStatus.EN_ROUTE))
    }
}
