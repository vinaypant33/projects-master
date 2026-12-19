// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.fieldservice.app.AppContainer
import com.example.fieldservice.app.location.CurrentLocation
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.workflow.FailureReason
import com.example.fieldservice.core.workflow.TransitionRequest
import com.example.fieldservice.core.workflow.TransitionResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

class JobDetailViewModel(private val container: AppContainer, val jobId: String) : ViewModel() {
    val job = container.jobs.job(jobId)
    val message = MutableStateFlow<String?>(null)

    /** Set when arrival was refused by the geofence, so the screen can offer an override. */
    val needsOverride = MutableStateFlow(false)

    fun move(to: JobStatus, proof: ProofOfDelivery? = null, reason: FailureReason? = null, note: String = "",
             override: Boolean = false) = viewModelScope.launch {
        val here = CurrentLocation.get(container.context)
        val result = container.jobs.transition(jobId, TransitionRequest(to, System.currentTimeMillis(),
            container.driverId, here, reason, proof, note, override))
        when (result) {
            is TransitionResult.Accepted -> {
                message.value = null
                needsOverride.value = false
                container.requestSync()
            }
            is TransitionResult.Rejected -> {
                message.value = result.reason
                needsOverride.value = to == JobStatus.ARRIVED && result.reason.startsWith("you are")
            }
        }
    }

    fun note(text: String) = viewModelScope.launch {
        container.jobs.addNote(jobId, text, System.currentTimeMillis())
        container.requestSync()
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun JobDetailScreen(container: AppContainer, jobId: String, onBack: () -> Unit,
                    vm: JobDetailViewModel = viewModel(key = jobId) { JobDetailViewModel(container, jobId) }) {
    val job by vm.job.collectAsState(initial = null)
    val message by vm.message.collectAsState()
    val needsOverride by vm.needsOverride.collectAsState()
    var askProof by remember { mutableStateOf(false) }
    var askFailure by remember { mutableStateOf(false) }
    var noteText by remember { mutableStateOf("") }

    Scaffold(topBar = { TopAppBar(title = { Text(job?.customer ?: "Job") }, navigationIcon = { TextButton(onClick = onBack) { Text("Back") } }) }) { padding ->
        val j = job ?: return@Scaffold
        Column(Modifier.padding(padding).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(j.address, style = MaterialTheme.typography.titleMedium)
            Text("${j.type}  status ${j.status}")
            if (j.notes.isNotBlank()) Text("Notes:\n${j.notes}")
            j.failureReason?.let { Text("Failed: $it") }
            j.proof?.let { Text("Received by ${it.receivedBy}") }
            message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            if (needsOverride) {
                Button(onClick = { vm.move(JobStatus.ARRIVED, override = true) }) { Text("I am at the site (override GPS)") }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (next in container.jobs.allowedNext(j)) {
                    Button(onClick = {
                        when (next) {
                            JobStatus.COMPLETED -> askProof = true
                            JobStatus.FAILED -> askFailure = true
                            else -> vm.move(next)
                        }
                    }) { Text(next.name.replace('_', ' ').lowercase().replaceFirstChar { it.uppercase() }) }
                }
            }
            OutlinedTextField(noteText, { noteText = it }, label = { Text("Add a note") })
            Button(onClick = { vm.note(noteText); noteText = "" }, enabled = noteText.isNotBlank()) { Text("Save note") }
        }
    }

    if (askProof) {
        var name by remember { mutableStateOf("") }
        AlertDialog(onDismissRequest = { askProof = false },
            title = { Text("Proof of delivery") },
            text = { OutlinedTextField(name, { name = it }, label = { Text("Received by") }) },
            confirmButton = {
                TextButton(enabled = name.isNotBlank(), onClick = {
                    vm.move(JobStatus.COMPLETED, proof = ProofOfDelivery(name.trim()))
                    askProof = false
                }) { Text("Complete") }
            },
            dismissButton = { TextButton(onClick = { askProof = false }) { Text("Cancel") } })
    }
    if (askFailure) {
        AlertDialog(onDismissRequest = { askFailure = false },
            title = { Text("Why couldn't the job be done?") },
            text = {
                Column {
                    for (r in FailureReason.entries.filter { it != FailureReason.OTHER }) {
                        TextButton(onClick = { vm.move(JobStatus.FAILED, reason = r); askFailure = false }) {
                            Text(r.name.replace('_', ' ').lowercase())
                        }
                    }
                }
            },
            confirmButton = {},
            dismissButton = { TextButton(onClick = { askFailure = false }) { Text("Cancel") } })
    }
}
