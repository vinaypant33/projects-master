package com.example.fieldservice.core.route

import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.LatLng

data class RouteStop(
    val job: Job,
    val legKm: Double,
    val arrival: Long,
    /** Waiting time when arriving before the customer's window opens. */
    val waitMinutes: Double,
    val lateMinutes: Double,
    val departure: Long,
)

data class RoutePlan(val stops: List<RouteStop>) {
    val distanceKm: Double get() = stops.sumOf { it.legKm }
    val lateStops: Int get() = stops.count { it.lateMinutes > 0 }
    val lateMinutes: Double get() = stops.sumOf { it.lateMinutes }
    val finish: Long? get() = stops.lastOrNull()?.departure
    val onTimeRate: Double get() = if (stops.isEmpty()) 1.0 else 1.0 - lateStops.toDouble() / stops.size
}

/**
 * Orders a driver's open stops. Travel time comes from straight-line distance
 * times a road detour factor at an average city speed, so it works offline
 * with no routing service; the app can swap in road distances later.
 *
 * Cost = kilometres + [latePenaltyPerMinute] x minutes late, so a slightly
 * longer route that keeps customers' time windows wins.
 */
class RoutePlanner(
    private val speedKmh: Double = 25.0,
    private val roadFactor: Double = 1.3,
    private val latePenaltyPerMinute: Double = 0.5,
) {
    fun legKm(a: LatLng, b: LatLng): Double = Geo.distanceM(a, b) / 1000 * roadFactor

    fun travelMillis(km: Double): Long = (km / speedKmh * 3_600_000).toLong()

    /** Simulates driving the stops in the given order. */
    fun evaluate(start: LatLng, startTime: Long, order: List<Job>): RoutePlan {
        var here = start
        var clock = startTime
        val stops = order.map { job ->
            val km = legKm(here, job.location)
            val arrival = clock + travelMillis(km)
            val serviceStart = maxOf(arrival, job.windowStart)
            val wait = (serviceStart - arrival) / 60_000.0
            val late = maxOf(0L, serviceStart - job.windowEnd) / 60_000.0
            val departure = serviceStart + job.serviceMinutes * 60_000L
            here = job.location
            clock = departure
            RouteStop(job, km, arrival, wait, late, departure)
        }
        return RoutePlan(stops)
    }

    fun cost(plan: RoutePlan): Double = plan.distanceKm + latePenaltyPerMinute * plan.lateMinutes

    /** Greedy start: always drive to the closest remaining stop. */
    fun nearestNeighbour(start: LatLng, jobs: List<Job>): List<Job> {
        val left = jobs.toMutableList()
        val order = ArrayList<Job>(jobs.size)
        var here = start
        while (left.isNotEmpty()) {
            val next = left.minBy { Geo.distanceM(here, it.location) }
            left.remove(next)
            order.add(next)
            here = next.location
        }
        return order
    }

    /**
     * 2-opt: reverse any stretch of the route that lowers the cost, until no
     * reversal helps (or [maxPasses] is reached).
     */
    fun twoOpt(start: LatLng, startTime: Long, order: List<Job>, maxPasses: Int = 50): List<Job> {
        var best = order
        var bestCost = cost(evaluate(start, startTime, best))
        var pass = 0
        var improved = true
        while (improved && pass++ < maxPasses) {
            improved = false
            for (i in 0 until best.size - 1) {
                for (k in i + 1 until best.size) {
                    val candidate = best.subList(0, i) + best.subList(i, k + 1).reversed() + best.subList(k + 1, best.size)
                    val c = cost(evaluate(start, startTime, candidate))
                    if (c < bestCost - 1e-9) {
                        best = candidate
                        bestCost = c
                        improved = true
                    }
                }
            }
        }
        return best
    }

    /** Plans the open (non-final) jobs from where the driver is now. */
    fun plan(start: LatLng, startTime: Long, jobs: List<Job>): RoutePlan {
        val open = jobs.filterNot { it.status.isTerminal }
        return evaluate(start, startTime, twoOpt(start, startTime, nearestNeighbour(start, open)))
    }
}
