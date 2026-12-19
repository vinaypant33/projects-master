// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.expenses.app.AppContainer
import com.example.expenses.core.model.DefaultCategories
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.model.sum
import java.time.format.DateTimeFormatter

private val dayFormat = DateTimeFormatter.ofPattern("EEE, d MMM")

/** All entries, newest first, grouped by day with each day's net. */
@Composable
fun TransactionsScreen(container: AppContainer, onAdd: () -> Unit, onOpen: (String) -> Unit) {
    val all by container.repository.transactions().collectAsState(initial = emptyList())
    val days = all.groupBy { it.date }.toSortedMap(compareByDescending { it })
    Scaffold(floatingActionButton = { ExtendedFloatingActionButton(onClick = onAdd) { Text("Add") } }) { padding ->
        LazyColumn(Modifier.padding(padding).fillMaxSize()) {
            for ((day, entries) in days) {
                item(key = day.toString()) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
                        Text(day.format(dayFormat), Modifier.weight(1f), fontWeight = FontWeight.SemiBold)
                        Text(entries.map { it.signed }.sum().format())
                    }
                    HorizontalDivider()
                }
                items(entries, key = { it.id }) { t -> EntryRow(t, onOpen) }
            }
        }
    }
}

@Composable
private fun EntryRow(t: Transaction, onOpen: (String) -> Unit) {
    val category = DefaultCategories.byId[t.categoryId]
    Row(Modifier.fillMaxWidth().clickable { onOpen(t.id) }.padding(horizontal = 16.dp, vertical = 10.dp)) {
        Column(Modifier.weight(1f)) {
            Text(t.payee.ifBlank { category?.name ?: t.categoryId })
            Text((category?.name ?: t.categoryId) + if (t.recurringId != null) "  (repeats)" else "",
                style = MaterialTheme.typography.bodySmall)
        }
        Text(
            (if (t.kind == Kind.INCOME) "+" else "-") + t.amount.format(),
            color = if (t.kind == Kind.INCOME) Color(0xFF2E7D32) else Color.Unspecified,
        )
    }
}

internal fun Money.rupees() = "₹" + format()
