package com.example.fieldservice.core.geo

import com.example.fieldservice.core.model.LatLng
import kotlin.math.cos

/** One GPS reading from the phone. [accuracyM] is the reported 68% radius. */
data class Fix(val point: LatLng, val time: Long, val accuracyM: Float = 10f)

/**
 * Cleans and summarises the breadcrumb trail recorded while a driver is on shift.
 * Raw phone GPS has outliers (a fix 2 km away for one second); counting them
 * would inflate mileage and draw spikes on the map.
 */
object Track {
    /**
     * Drops fixes that are too inaccurate, or that would need an impossible speed
     * from the last accepted fix, or that arrive out of order.
     */
    fun clean(fixes: List<Fix>, maxAccuracyM: Float = 50f, maxSpeedKmh: Double = 150.0): List<Fix> {
        val out = ArrayList<Fix>(fixes.size)
        for (f in fixes.sortedBy { it.time }) {
            if (f.accuracyM > maxAccuracyM) continue
            val last = out.lastOrNull()
            if (last != null) {
                val seconds = (f.time - last.time) / 1000.0
                if (seconds <= 0) continue
                val kmh = Geo.distanceM(last.point, f.point) / seconds * 3.6
                if (kmh > maxSpeedKmh) continue
            }
            out.add(f)
        }
        return out
    }

    /**
     * Douglas-Peucker simplification: keeps the shape of the route within
     * [toleranceM] metres using far fewer points (cheaper to upload and draw).
     */
    fun simplify(points: List<LatLng>, toleranceM: Double = 10.0): List<LatLng> {
        if (points.size < 3) return points
        val keep = BooleanArray(points.size)
        keep[0] = true
        keep[points.lastIndex] = true
        val stack = ArrayDeque<Pair<Int, Int>>()
        stack.addLast(0 to points.lastIndex)
        while (stack.isNotEmpty()) {
            val (start, end) = stack.removeLast()
            var maxDist = 0.0
            var index = -1
            for (i in start + 1 until end) {
                val d = crossTrackM(points[i], points[start], points[end])
                if (d > maxDist) {
                    maxDist = d
                    index = i
                }
            }
            if (index >= 0 && maxDist > toleranceM) {
                keep[index] = true
                stack.addLast(start to index)
                stack.addLast(index to end)
            }
        }
        return points.filterIndexed { i, _ -> keep[i] }
    }

    /** Distance from p to the segment a-b, on a local flat projection (fine at city scale). */
    fun crossTrackM(p: LatLng, a: LatLng, b: LatLng): Double {
        val k = Math.toRadians(1.0) * Geo.EARTH_RADIUS_M
        val cosLat = cos(Math.toRadians(a.lat))
        fun x(q: LatLng) = (q.lng - a.lng) * k * cosLat
        fun y(q: LatLng) = (q.lat - a.lat) * k
        val bx = x(b); val by = y(b); val px = x(p); val py = y(p)
        val len2 = bx * bx + by * by
        if (len2 == 0.0) return Math.hypot(px, py)
        val t = ((px * bx + py * by) / len2).coerceIn(0.0, 1.0)
        return Math.hypot(px - t * bx, py - t * by)
    }

    data class Summary(val distanceKm: Double, val movingMinutes: Double, val stops: Int, val pointsKept: Int)

    /**
     * Distance, time spent moving, and number of stops (stationary for at least
     * [stopMinutes] within [stopRadiusM]).
     */
    fun summarise(raw: List<Fix>, stopRadiusM: Double = 60.0, stopMinutes: Double = 3.0): Summary {
        val fixes = clean(raw)
        if (fixes.size < 2) return Summary(0.0, 0.0, 0, fixes.size)
        var moving = 0.0
        var stops = 0
        var anchor = fixes.first()
        var anchoredSince = anchor.time
        var counted = false
        for ((a, b) in fixes.zipWithNext()) {
            val d = Geo.distanceM(a.point, b.point)
            val minutes = (b.time - a.time) / 60_000.0
            if (d / (minutes * 60).coerceAtLeast(1.0) > 0.8) moving += minutes // faster than ~3 km/h
            if (Geo.distanceM(anchor.point, b.point) <= stopRadiusM) {
                if (!counted && (b.time - anchoredSince) / 60_000.0 >= stopMinutes) {
                    stops++
                    counted = true
                }
            } else {
                anchor = b
                anchoredSince = b.time
                counted = false
            }
        }
        val path = simplify(fixes.map { it.point }, 5.0)
        return Summary(Geo.pathLengthM(fixes.map { it.point }) / 1000, moving, stops, path.size)
    }
}
