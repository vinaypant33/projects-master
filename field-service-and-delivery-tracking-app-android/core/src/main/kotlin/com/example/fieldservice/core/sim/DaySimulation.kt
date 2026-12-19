package com.example.fieldservice.core.sim

import com.example.fieldservice.core.geo.Fix
import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.geo.Track
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.route.RoutePlanner
import com.example.fieldservice.core.sync.ConflictKind
import com.example.fieldservice.core.sync.InMemoryServer
import com.example.fieldservice.core.sync.LocalStore
import com.example.fieldservice.core.sync.SyncEngine
import com.example.fieldservice.core.workflow.FailureReason
import com.example.fieldservice.core.workflow.TransitionRequest
import com.example.fieldservice.core.workflow.TransitionResult
import kotlin.math.atan2
import kotlin.random.Random

data class DriverDay(
    val driver: String,
    val jobs: Int,
    val greedyKm: Double,
    val greedyLateStops: Int,
    val plannedKm: Double,
    val lateStops: Int,
    val gpsKm: Double,
    val completed: Int,
    val failed: Int,
    val cancelledByOffice: Int,
    val geofenceOverrides: Int,
    val syncAttempts: Int,
    val failedSyncs: Int,
    val maxOutbox: Int,
    val conflicts: Map<ConflictKind, Int>,
    val inSyncAtEnd: Boolean,
)

/**
 * A synthetic working day for a small fleet, driven through the real planner,
 * workflow and sync engine: noisy GPS, dead zones where the phone has no
 * signal, failed deliveries, and the office cancelling jobs mid-route.
 * Seeded, so every run gives the same numbers.
 */
class DaySimulation(private val seed: Int = 21, private val drivers: Int = 4, private val jobsPerDriver: Int = 15) {
    private val rnd = Random(seed)
    private val depot = LatLng(12.9716, 77.5946)
    private val dayStart = 1_751_340_600_000L // 2025-07-01 09:00 IST
    private val minute = 60_000L

    fun run(): List<DriverDay> {
        val all = (1..drivers * jobsPerDriver).map { i ->
            val loc = Geo.offset(depot, rnd.nextDouble(1_000.0, 12_000.0), rnd.nextDouble(0.0, 360.0))
            val windowStart = dayStart + rnd.nextInt(0, 7) * 60 * minute
            Job("J%03d".format(i), JobType.entries[rnd.nextInt(JobType.entries.size)], "Customer $i",
                "Synthetic address $i", loc, windowStart, windowStart + 3 * 60 * minute,
                serviceMinutes = rnd.nextInt(5, 21), version = 1)
        }
        // split the city into sectors, one per driver
        val assigned = all.map { j ->
            val angle = (Math.toDegrees(atan2(j.location.lng - depot.lng, j.location.lat - depot.lat)) + 360) % 360
            j.copy(assignedTo = "driver-${(angle / (360.0 / drivers)).toInt() + 1}")
        }
        val server = InMemoryServer(assigned)
        return (1..drivers).map { simulateDriver("driver-$it", server, assigned.filter { j -> j.assignedTo == "driver-$it" }) }
    }

    private fun simulateDriver(driver: String, server: InMemoryServer, jobs: List<Job>): DriverDay {
        val planner = RoutePlanner()
        val store = LocalStore()
        var opSeq = 0
        val engine = SyncEngine(store, server, driver, newOpId = { "$driver-${++opSeq}" })
        engine.sync()

        val greedy = planner.evaluate(depot, dayStart, planner.nearestNeighbour(depot, jobs))
        val plan = planner.plan(depot, dayStart, jobs)
        // two dead zones a day, 20-50 minutes each
        val deadZones = (1..2).map {
            val s = dayStart + rnd.nextLong(30, 420) * minute
            s until s + rnd.nextLong(20, 51) * minute
        }
        fun online(t: Long) = deadZones.none { t in it }
        val cancelAt = dayStart + rnd.nextLong(60, 300) * minute
        val toCancel = plan.stops.map { it.job.id }.shuffled(rnd).take(1).toSet()

        val fixes = ArrayList<Fix>()
        var clock = dayStart
        var here = depot
        var overrides = 0
        var completed = 0
        var failed = 0
        var syncAttempts = 0
        var failedSyncs = 0
        var maxOutbox = 0
        var lastSync = clock
        var cancelled = false

        fun maybeSync(force: Boolean = false) {
            maxOutbox = maxOf(maxOutbox, store.outbox.size)
            if (!force && clock - lastSync < 5 * minute) return
            if (!cancelled && clock >= cancelAt) {
                // the office only cancels what it believes is still open (it may not have heard about a completion yet)
                toCancel.filterNot { server.job(it).status.isTerminal }
                    .forEach { id -> server.officeEdit(id, cancelAt) { it.copy(status = JobStatus.CANCELLED) } }
                cancelled = true
            }
            server.online = online(clock)
            syncAttempts++
            if (!engine.sync().ok) failedSyncs++
            lastSync = clock
            server.online = true
        }

        for (stop in plan.stops) {
            val id = stop.job.id
            if (engine.job(id).status.isTerminal) continue // the office cancelled it and we already know
            val site = stop.job.location
            engine.transition(id, TransitionRequest(JobStatus.EN_ROUTE, clock, driver, here))
            // drive there in 15-second steps, recording GPS with noise and the odd outlier
            val legM = Geo.distanceM(here, site)
            val bearing = Geo.bearingDeg(here, site)
            val legMs = planner.travelMillis(planner.legKm(here, site))
            val steps = maxOf(1, (legMs / 15_000).toInt())
            for (s in 1..steps) {
                clock += legMs / steps
                val truePos = Geo.offset(here, legM * s / steps, bearing)
                val outlier = rnd.nextDouble() < 0.01
                val noisy = Geo.offset(truePos, if (outlier) rnd.nextDouble(800.0, 2_000.0) else rnd.nextDouble(0.0, 15.0),
                    rnd.nextDouble(0.0, 360.0))
                fixes.add(Fix(noisy, clock, if (outlier) 12f else rnd.nextDouble(4.0, 25.0).toFloat()))
                if (s % 20 == 0) maybeSync()
            }
            here = site
            clock = maxOf(clock, stop.job.windowStart)
            maybeSync()
            if (engine.job(id).status == JobStatus.CANCELLED) continue // found out on arrival

            // arrival uses the last GPS fix, which is noisy; 3% of fixes are badly off
            val gps = if (rnd.nextDouble() < 0.03) Geo.offset(site, rnd.nextDouble(160.0, 400.0), rnd.nextDouble(0.0, 360.0)) else fixes.last().point
            var arrival = engine.transition(id, TransitionRequest(JobStatus.ARRIVED, clock, driver, gps))
            if (arrival is TransitionResult.Rejected) {
                overrides++
                arrival = engine.transition(id, TransitionRequest(JobStatus.ARRIVED, clock, driver, gps, overrideGeofence = true))
            }
            check(arrival is TransitionResult.Accepted) { "arrival failed: $arrival" }
            engine.transition(id, TransitionRequest(JobStatus.IN_PROGRESS, clock, driver, site))
            clock += stop.job.serviceMinutes * minute
            if (rnd.nextDouble() < 0.07) {
                engine.transition(id, TransitionRequest(JobStatus.FAILED, clock, driver, site,
                    failureReason = FailureReason.CUSTOMER_ABSENT, note = "no answer after two calls"))
                failed++
            } else {
                engine.transition(id, TransitionRequest(JobStatus.COMPLETED, clock, driver, site,
                    proof = ProofOfDelivery("Recipient ${id.takeLast(3)}", photoCount = rnd.nextInt(0, 3))))
                completed++
            }
            maybeSync()
        }
        // end of shift: keep trying until everything is uploaded
        while (store.outbox.isNotEmpty() || !online(clock)) {
            clock += 5 * minute
            maybeSync(force = true)
        }
        maybeSync(force = true)

        val conflicts = server.conflicts.filter { c -> jobs.any { it.id == c.jobId } }.groupingBy { it.kind }.eachCount()
        val inSync = jobs.all { engine.job(it.id) == server.job(it.id) }
        val cancelledCount = jobs.count { server.job(it.id).status == JobStatus.CANCELLED }
        return DriverDay(driver, jobs.size, greedy.distanceKm, greedy.lateStops, plan.distanceKm, plan.lateStops,
            Track.summarise(fixes).distanceKm, completed, failed, cancelledCount, overrides,
            syncAttempts, failedSyncs, maxOutbox, conflicts, inSync)
    }
}

fun main(args: Array<String>) {
    val days = DaySimulation(seed = args.firstOrNull()?.toInt() ?: 21).run()
    println("driver    jobs  greedy km (late)  planned km  late  gps km  done  failed  cancelled  overrides  syncs  failed  max outbox  conflicts  in sync")
    for (d in days) {
        println("%-9s %4d %10.1f (%3d) %11.1f %5d %7.1f %5d %7d %10d %10d %6d %7d %11d  %-9s  %s".format(
            d.driver, d.jobs, d.greedyKm, d.greedyLateStops, d.plannedKm, d.lateStops, d.gpsKm, d.completed, d.failed, d.cancelledByOffice,
            d.geofenceOverrides, d.syncAttempts, d.failedSyncs, d.maxOutbox,
            d.conflicts.entries.joinToString(",") { "${it.key.name.lowercase()}=${it.value}" }.ifEmpty { "-" }, d.inSyncAtEnd))
    }
    val greedy = days.sumOf { it.greedyKm }
    val planned = days.sumOf { it.plannedKm }
    println("fleet: %d jobs; nearest-neighbour route %.1f km with %d late stops; planned route %.1f km with %d late stops; all phones in sync: %s".format(
        days.sumOf { it.jobs }, greedy, days.sumOf { it.greedyLateStops }, planned, days.sumOf { it.lateStops },
        days.all { it.inSyncAtEnd }))
}
