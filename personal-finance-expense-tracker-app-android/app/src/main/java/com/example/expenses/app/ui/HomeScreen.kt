// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.expenses.app.AppContainer
import com.example.expenses.core.model.DefaultCategories
import com.example.expenses.core.report.CategoryChange
import com.example.expenses.core.report.MonthSummary
import com.example.expenses.core.report.Reports
import com.example.expenses.core.report.Slice
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import java.time.YearMonth

data class HomeState(
    val month: MonthSummary? = null,
    val slices: List<Slice> = emptyList(),
    val trend: List<MonthSummary> = emptyList(),
    val changes: List<CategoryChange> = emptyList(),
)

class HomeViewModel(container: AppContainer) : ViewModel() {
    val state = container.repository.transactions().map { txs ->
        val now = YearMonth.now()
        HomeState(Reports.summary(now, txs), Reports.breakdown(now, txs), Reports.trend(now, 6, txs),
            Reports.biggestChanges(now, txs))
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), HomeState())
}

@Composable
fun HomeScreen(container: AppContainer, vm: HomeViewModel = viewModel { HomeViewModel(container) }) {
    val s by vm.state.collectAsState()
    Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        s.month?.let { m ->
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp)) {
                    Text("This month", style = MaterialTheme.typography.titleMedium)
                    Text("In ₹${m.income.format()}   Out ₹${m.expense.format()}")
                    Text("Saved ₹${m.net.format()} (%.0f%% of income)".format(100 * m.savingsRate))
                }
            }
        }
        Text("Where it went", style = MaterialTheme.typography.titleMedium)
        CategoryDonut(s.slices)
        Text("Last 6 months", style = MaterialTheme.typography.titleMedium)
        TrendBars(s.trend)
        if (s.changes.isNotEmpty()) {
            Text("Compared with last month", style = MaterialTheme.typography.titleMedium)
            for (c in s.changes) {
                val name = DefaultCategories.byId[c.categoryId]?.name ?: c.categoryId
                val sign = if (c.change.isNegative) "-" else "+"
                Text("$name: $sign₹${c.change.abs().format()}")
            }
        }
    }
}
