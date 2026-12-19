// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.location

import android.annotation.SuppressLint
import android.content.Context
import com.example.fieldservice.core.model.LatLng
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.tasks.await

/** One fresh fix for status changes (arrival is checked against the site). */
object CurrentLocation {
    @SuppressLint("MissingPermission") // callers check LocationTrackingService.hasPermission first
    suspend fun get(context: Context): LatLng? {
        if (!LocationTrackingService.hasPermission(context)) return null
        val loc = LocationServices.getFusedLocationProviderClient(context)
            .getCurrentLocation(Priority.PRIORITY_HIGH_ACCURACY, CancellationTokenSource().token)
            .await() ?: return null
        return LatLng(loc.latitude, loc.longitude)
    }
}
