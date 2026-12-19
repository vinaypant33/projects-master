// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.fieldservice.app.AppContainer
import com.example.fieldservice.core.geo.Track
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.route.RoutePlanner
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.BitmapDescriptorFactory
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.Marker
import com.google.maps.android.compose.MarkerState
import com.google.maps.android.compose.Polyline
import com.google.maps.android.compose.rememberCameraPositionState
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import java.util.Calendar
import com.google.android.gms.maps.model.LatLng as MapsLatLng

data class MapState(
    val jobs: List<Job> = emptyList(),
    val plannedPath: List<LatLng> = emptyList(),
    val trail: List<LatLng> = emptyList(),
    val trailKm: Double = 0.0,
)

class RouteMapViewModel(container: AppContainer, private val depot: LatLng = LatLng(12.9716, 77.5946)) : ViewModel() {
    private val startOfDay = Calendar.getInstance().apply {
        set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0)
    }.timeInMillis

    val state = combine(container.jobs.jobs(), container.db.fixes().observeSince(startOfDay)) { jobs, fixes ->
        val plan = RoutePlanner().plan(depot, System.currentTimeMillis(), jobs)
        // clean outliers and thin the trail before drawing it
        val clean = Track.clean(fixes.map { it.toModel() })
        MapState(
            jobs = jobs,
            plannedPath = listOf(depot) + plan.stops.map { it.job.location },
            trail = Track.simplify(clean.map { it.point }, toleranceM = 8.0),
            trailKm = Track.summarise(clean).distanceKm,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MapState())
}

private fun LatLng.maps() = MapsLatLng(lat, lng)

private fun hue(status: JobStatus) = when (status) {
    JobStatus.COMPLETED -> BitmapDescriptorFactory.HUE_GREEN
    JobStatus.FAILED, JobStatus.CANCELLED -> BitmapDescriptorFactory.HUE_RED
    JobStatus.ARRIVED, JobStatus.IN_PROGRESS -> BitmapDescriptorFactory.HUE_YELLOW
    else -> BitmapDescriptorFactory.HUE_AZURE
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RouteMapScreen(container: AppContainer, onBack: () -> Unit,
                   vm: RouteMapViewModel = viewModel { RouteMapViewModel(container) }) {
    val state by vm.state.collectAsState()
    val camera = rememberCameraPositionState()
    Scaffold(topBar = {
        TopAppBar(title = { Text("Route - %.1f km driven".format(state.trailKm)) },
            navigationIcon = { TextButton(onClick = onBack) { Text("Back") } })
    }) { padding ->
        GoogleMap(
            modifier = Modifier.padding(padding).fillMaxSize(),
            cameraPositionState = camera,
            onMapLoaded = {
                state.jobs.firstOrNull()?.let { camera.move(CameraUpdateFactory.newLatLngZoom(it.location.maps(), 12f)) }
            },
        ) {
            for (job in state.jobs) {
                Marker(
                    state = MarkerState(position = job.location.maps()),
                    title = job.customer,
                    snippet = "${job.type} - ${job.status}",
                    icon = BitmapDescriptorFactory.defaultMarker(hue(job.status)),
                )
            }
            Polyline(points = state.plannedPath.map { it.maps() }, color = Color(0xFF1E88E5), width = 8f)
            Polyline(points = state.trail.map { it.maps() }, color = Color(0xFF43A047), width = 6f)
        }
    }
}
