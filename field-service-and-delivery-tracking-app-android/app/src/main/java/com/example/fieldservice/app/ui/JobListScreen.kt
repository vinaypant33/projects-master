// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.fieldservice.app.AppContainer
import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.route.RoutePlan
import com.example.fieldservice.core.route.RoutePlanner
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class JobListState(val plan: RoutePlan? = null, val done: List<Job> = emptyList(), val pendingUploads: Int = 0)

/** Today's stops in planned order (core RoutePlanner), finished jobs below. */
class JobListViewModel(container: AppContainer, private val depot: LatLng = LatLng(12.9716, 77.5946)) : ViewModel() {
    private val planner = RoutePlanner()

    val state: StateFlow<JobListState> = combine(container.jobs.jobs(), container.jobs.pendingUploads()) { jobs, pending ->
        JobListState(
            plan = planner.plan(depot, System.currentTimeMillis(), jobs),
            done = jobs.filter { it.status.isTerminal },
            pendingUploads = pending,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), JobListState())
}

private val timeFormat = SimpleDateFormat("HH:mm", Locale.getDefault())

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun JobListScreen(
    container: AppContainer,
    onOpen: (String) -> Unit,
    onStartShift: () -> Unit,
    onEndShift: () -> Unit,
    onMap: () -> Unit,
    vm: JobListViewModel = viewModel { JobListViewModel(container) },
) {
    val state by vm.state.collectAsState()
    Scaffold(topBar = { TopAppBar(title = { Text("Today's stops") }) }) { padding ->
        Column(Modifier.padding(padding).fillMaxSize().padding(12.dp)) {
            Row {
                Button(onClick = onStartShift) { Text("Start shift") }
                Spacer(Modifier.width(8.dp))
                OutlinedButton(onClick = onEndShift) { Text("End shift") }
                Spacer(Modifier.width(8.dp))
                OutlinedButton(onClick = onMap) { Text("Map") }
            }
            val plan = state.plan
            if (plan != null) {
                Text("%d stops, %.1f km, %d at risk of being late".format(plan.stops.size, plan.distanceKm, plan.lateStops),
                    style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 8.dp))
            }
            if (state.pendingUploads > 0) {
                AssistChip(onClick = container::requestSync, label = { Text("${state.pendingUploads} changes waiting for signal") })
            }
            LazyColumn {
                items(plan?.stops.orEmpty(), key = { it.job.id }) { stop ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 4.dp).clickable { onOpen(stop.job.id) }) {
                        Column(Modifier.padding(12.dp)) {
                            Text("${stop.job.customer} - ${stop.job.type}", style = MaterialTheme.typography.titleMedium)
                            Text(stop.job.address)
                            Text("ETA ${timeFormat.format(Date(stop.arrival))}  window ${timeFormat.format(Date(stop.job.windowStart))}-" +
                                "${timeFormat.format(Date(stop.job.windowEnd))}  ${stop.job.status}" +
                                if (stop.lateMinutes > 0) "  (late by ${stop.lateMinutes.toInt()} min)" else "")
                        }
                    }
                }
                items(state.done, key = { "done-" + it.id }) { job ->
                    Text("${job.customer}: ${job.status}", Modifier.padding(8.dp).clickable { onOpen(job.id) })
                }
            }
        }
    }
}
