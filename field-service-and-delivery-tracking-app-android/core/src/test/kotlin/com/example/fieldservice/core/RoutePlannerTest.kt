package com.example.fieldservice.core

import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.route.RoutePlanner
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class RoutePlannerTest {
    private val depot = LatLng(12.9716, 77.5946)
    private val hour = 3_600_000L
    private val planner = RoutePlanner()

    private fun job(id: String, km: Double, bearing: Double, from: Long = 0, to: Long = 10 * hour) =
        Job(id, JobType.DELIVERY, id, "", Geo.offset(depot, km * 1000, bearing), from, to)

    @Test
    fun `travel time follows distance road factor and speed`() {
        val j = job("A", 10.0, 90.0)
        val plan = planner.evaluate(depot, 0, listOf(j))
        assertEquals(13.0, plan.distanceKm, 0.01)                 // 10 km x 1.3
        assertEquals(13.0 / 25 * 60, plan.stops[0].arrival / 60_000.0, 0.1)
        assertEquals(plan.stops[0].arrival + 10 * 60_000, plan.finish)
    }

    @Test
    fun `early arrival waits and late arrival is counted`() {
        val early = job("E", 1.0, 0.0, from = 2 * hour, to = 3 * hour)
        val late = job("L", 1.0, 180.0, from = 0, to = 2 * hour)
        val plan = planner.evaluate(depot, 0, listOf(early, late))
        assertTrue(plan.stops[0].waitMinutes > 100)
        assertTrue(plan.stops[1].lateMinutes > 0)
        assertEquals(1, plan.lateStops)
    }

    @Test
    fun `two-opt untangles a crossing route`() {
        // four stops on a square, visited in a crossing order
        val a = job("A", 2.0, 0.0); val b = job("B", 2.0, 90.0); val c = job("C", 2.0, 180.0); val d = job("D", 2.0, 270.0)
        val crossing = listOf(a, c, b, d)
        val fixed = planner.twoOpt(depot, 0, crossing)
        assertTrue(planner.evaluate(depot, 0, fixed).distanceKm < planner.evaluate(depot, 0, crossing).distanceKm - 1)
    }

    @Test
    fun `time windows can beat pure distance`() {
        // B is far but must be served first; A is close but has all day
        val a = job("A", 1.0, 0.0)
        val b = job("B", 6.0, 180.0, from = 0, to = hour / 3) // going to A first would be ~15 min late
        val plan = planner.plan(depot, 0, listOf(a, b))
        assertEquals(listOf("B", "A"), plan.stops.map { it.job.id })
        assertEquals(0, plan.lateStops)
    }

    @Test
    fun `final jobs are left out and optimised route is never worse than greedy`() {
        val rnd = Random(5)
        val jobs = (1..12).map { job("J$it", rnd.nextDouble(0.5, 8.0), rnd.nextDouble(0.0, 360.0)) } +
            job("DONE", 1.0, 1.0).copy(status = JobStatus.COMPLETED)
        val plan = planner.plan(depot, 0, jobs)
        assertEquals(12, plan.stops.size)
        val greedy = planner.evaluate(depot, 0, planner.nearestNeighbour(depot, jobs.dropLast(1)))
        assertTrue(planner.cost(plan) <= planner.cost(greedy))
    }
}
