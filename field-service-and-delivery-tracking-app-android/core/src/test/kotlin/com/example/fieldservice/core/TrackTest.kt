package com.example.fieldservice.core

import com.example.fieldservice.core.geo.Fix
import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.geo.Track
import com.example.fieldservice.core.model.LatLng
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TrackTest {
    private val start = LatLng(12.9716, 77.5946)

    /** Drive east at 36 km/h (10 m/s), one fix every 10 s. */
    private fun drive(seconds: Int, from: LatLng = start, t0: Long = 0): List<Fix> =
        (0..seconds / 10).map { i -> Fix(Geo.offset(from, i * 100.0, 90.0), t0 + i * 10_000L) }

    @Test
    fun `outliers and inaccurate fixes are dropped`() {
        val good = drive(60)
        val spike = Fix(Geo.offset(start, 3_000.0, 0.0), 25_000)    // 3 km away in 5 s
        val blurry = Fix(start, 35_000, accuracyM = 200f)
        val cleaned = Track.clean(good + spike + blurry)
        assertEquals(good, cleaned)
    }

    @Test
    fun `straight line simplifies to its end points`() {
        val pts = drive(300).map { it.point }
        assertEquals(listOf(pts.first(), pts.last()), Track.simplify(pts, 5.0))
    }

    @Test
    fun `a corner is kept`() {
        val east = drive(100).map { it.point }
        val corner = east.last()
        val north = (1..10).map { Geo.offset(corner, it * 100.0, 0.0) }
        val simple = Track.simplify(east + north, 5.0)
        assertEquals(3, simple.size)
        assertEquals(corner, simple[1])
    }

    @Test
    fun `summary counts distance moving time and stops`() {
        val leg1 = drive(300)                                         // 3 km, 5 min
        val stopAt = leg1.last().point
        val parked = (1..36).map { Fix(stopAt, leg1.last().time + it * 10_000L) } // 6 min parked
        val leg2 = drive(120, from = stopAt, t0 = parked.last().time + 10_000).drop(1)
        val s = Track.summarise(leg1 + parked + leg2)
        assertEquals(4.2, s.distanceKm, 0.15)
        assertEquals(1, s.stops)
        assertTrue("moving ${s.movingMinutes}", s.movingMinutes in 6.5..7.5)
        assertTrue(s.pointsKept < 10)
    }
}
