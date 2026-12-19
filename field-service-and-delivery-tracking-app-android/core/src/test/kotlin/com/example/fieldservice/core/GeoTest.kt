package com.example.fieldservice.core

import com.example.fieldservice.core.geo.Geo
import com.example.fieldservice.core.model.LatLng
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class GeoTest {
    private val bengaluru = LatLng(12.9716, 77.5946)
    private val mysuru = LatLng(12.2958, 76.6394)

    @Test
    fun `haversine distance between two cities`() {
        // about 128 km as the crow flies
        assertEquals(128_000.0, Geo.distanceM(bengaluru, mysuru), 1_500.0)
        assertEquals(0.0, Geo.distanceM(bengaluru, bengaluru), 1e-9)
    }

    @Test
    fun `offset then distance round trips`() {
        val p = Geo.offset(bengaluru, 2_500.0, 60.0)
        assertEquals(2_500.0, Geo.distanceM(bengaluru, p), 0.5)
        assertEquals(60.0, Geo.bearingDeg(bengaluru, p), 0.1)
    }

    @Test
    fun `bearing due east and north`() {
        assertEquals(90.0, Geo.bearingDeg(LatLng(0.0, 0.0), LatLng(0.0, 1.0)), 1e-6)
        assertEquals(0.0, Geo.bearingDeg(LatLng(0.0, 0.0), LatLng(1.0, 0.0)), 1e-6)
    }

    @Test
    fun `invalid coordinates are rejected`() {
        assertThrows(IllegalArgumentException::class.java) { LatLng(91.0, 0.0) }
    }
}
