// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.example.expenses.app.AppContainer
import com.example.expenses.core.model.DefaultCategories
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import java.time.LocalDate

/** Add or edit one entry. The category is suggested from the payee as you type; tapping a chip overrides it. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun EditTransactionScreen(container: AppContainer, id: String, onDone: () -> Unit) {
    val repo = container.repository
    val scope = rememberCoroutineScope()
    var existing by remember { mutableStateOf<Transaction?>(null) }
    var kind by remember { mutableStateOf(Kind.EXPENSE) }
    var amount by remember { mutableStateOf("") }
    var payee by remember { mutableStateOf("") }
    var note by remember { mutableStateOf("") }
    var category by remember { mutableStateOf("other") }
    var userPicked by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(id) {
        if (id != "new") repo.transactions().first().firstOrNull { it.id == id }?.let { t ->
            existing = t; kind = t.kind; amount = t.amount.format().replace(",", ""); payee = t.payee
            note = t.note; category = t.categoryId; userPicked = true
        }
    }
    LaunchedEffect(payee, kind) {
        if (!userPicked) category = repo.suggest(payee, kind).categoryId
    }

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        SingleChoiceSegmentedButtonRow {
            Kind.entries.forEachIndexed { i, k ->
                SegmentedButton(selected = kind == k, onClick = { kind = k; userPicked = false },
                    shape = SegmentedButtonDefaults.itemShape(i, Kind.entries.size)) {
                    Text(if (k == Kind.EXPENSE) "Spent" else "Received")
                }
            }
        }
        OutlinedTextField(amount, { amount = it }, label = { Text("Amount (₹)") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
        OutlinedTextField(payee, { payee = it }, label = { Text("Paid to / from") })
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            for (c in DefaultCategories.all.filter { it.kind == kind }) {
                FilterChip(selected = category == c.id, onClick = { category = c.id; userPicked = true }, label = { Text(c.name) })
            }
        }
        OutlinedTextField(note, { note = it }, label = { Text("Note") })
        error?.let { Text(it) }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = {
                val money = try { Money.parse(amount) } catch (e: IllegalArgumentException) { null }
                if (money == null || money.minor <= 0) { error = "Enter an amount like 250 or 1,299.50"; return@Button }
                val t = Transaction(existing?.id ?: repo.newId(), existing?.date ?: LocalDate.now(), money, kind,
                    category, payee.trim(), note.trim(), existing?.recurringId)
                scope.launch { repo.save(t); onDone() }
            }) { Text("Save") }
            if (existing != null) OutlinedButton(onClick = { scope.launch { repo.delete(id); onDone() } }) { Text("Delete") }
        }
    }
}
