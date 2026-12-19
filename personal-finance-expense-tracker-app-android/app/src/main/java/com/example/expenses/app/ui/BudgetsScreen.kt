// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.expenses.app.AppContainer
import com.example.expenses.core.budget.Budget
import com.example.expenses.core.budget.BudgetCalculator
import com.example.expenses.core.budget.BudgetLevel
import com.example.expenses.core.budget.BudgetStatus
import com.example.expenses.core.model.DefaultCategories
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.YearMonth

class BudgetsViewModel(container: AppContainer) : ViewModel() {
    val overview = combine(container.repository.budgets(), container.repository.transactions()) { budgets, txs ->
        val today = LocalDate.now()
        BudgetCalculator().overview(budgets, YearMonth.from(today), txs, today)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)
}

private fun levelColor(level: BudgetLevel) = when (level) {
    BudgetLevel.OK -> Color(0xFF43A047)
    BudgetLevel.WARNING -> Color(0xFFFB8C00)
    BudgetLevel.ON_PACE_TO_OVERSPEND -> Color(0xFFF4511E)
    BudgetLevel.OVER -> Color(0xFFE53935)
}

@Composable
fun BudgetsScreen(container: AppContainer, vm: BudgetsViewModel = viewModel { BudgetsViewModel(container) }) {
    val overview by vm.overview.collectAsState()
    var editing by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    LazyColumn(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        overview?.let { o ->
            item {
                Text("Budgeted ₹${o.totalAvailable.format()}, spent ₹${o.totalSpent.format()} " +
                    "(₹${o.unbudgetedSpent.format()} outside any budget)", style = MaterialTheme.typography.bodyMedium)
            }
            items(o.statuses, key = { it.budget.categoryId }) { s -> BudgetCard(s) { editing = s.budget.categoryId } }
        }
        item {
            val unbudgeted = DefaultCategories.all.filter { c ->
                c.kind == Kind.EXPENSE && overview?.statuses?.none { it.budget.categoryId == c.id } != false
            }
            Text("Add a budget", style = MaterialTheme.typography.titleSmall)
            for (c in unbudgeted) TextButton(onClick = { editing = c.id }) { Text(c.name) }
        }
    }

    editing?.let { categoryId ->
        val current = overview?.statuses?.firstOrNull { it.budget.categoryId == categoryId }?.budget
        var limit by remember(categoryId) { mutableStateOf(current?.monthlyLimit?.format()?.replace(",", "") ?: "") }
        var rollover by remember(categoryId) { mutableStateOf(current?.rollover ?: false) }
        AlertDialog(
            onDismissRequest = { editing = null },
            title = { Text(DefaultCategories.byId[categoryId]?.name ?: categoryId) },
            text = {
                Column {
                    OutlinedTextField(limit, { limit = it }, label = { Text("Monthly limit (₹)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(rollover, { rollover = it })
                        Text("Carry unspent money (or overspend) into next month")
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    val money = runCatching { Money.parse(limit) }.getOrNull()
                    if (money != null && money.minor > 0) {
                        val budget = Budget(categoryId, money, rollover, current?.startMonth ?: YearMonth.now())
                        scope.launch { container.repository.saveBudget(budget) }
                        editing = null
                    }
                }) { Text("Save") }
            },
            dismissButton = { TextButton(onClick = { editing = null }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun BudgetCard(s: BudgetStatus, onEdit: () -> Unit) {
    val name = DefaultCategories.byId[s.budget.categoryId]?.name ?: s.budget.categoryId
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(name, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                TextButton(onClick = onEdit) { Text("Edit") }
            }
            LinearProgressIndicator(
                progress = { s.usedFraction.toFloat().coerceIn(0f, 1f) },
                color = levelColor(s.level),
                modifier = Modifier.fillMaxWidth(),
            )
            Text("₹${s.spent.format()} of ₹${s.available.format()}" +
                if (s.carriedOver.minor != 0L) " (incl. ₹${s.carriedOver.format()} carried over)" else "")
            Text(when (s.level) {
                BudgetLevel.OVER -> "Over by ₹${(s.spent - s.available).format()}"
                BudgetLevel.ON_PACE_TO_OVERSPEND -> "On pace for ₹${s.projected.format()}; about ₹${s.safeDailySpend.format()} a day keeps you inside"
                BudgetLevel.WARNING -> "₹${s.remaining.format()} left"
                BudgetLevel.OK -> "₹${s.remaining.format()} left, about ₹${s.safeDailySpend.format()} a day"
            }, style = MaterialTheme.typography.bodySmall, color = levelColor(s.level))
        }
    }
}
