// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.example.expenses.core.model.DefaultCategories
import com.example.expenses.core.report.MonthSummary
import com.example.expenses.core.report.Reports
import com.example.expenses.core.report.Slice

// Charts are drawn with Compose Canvas: no chart library, and the numbers
// (slices that add to exactly 100%, trend points) come from core's Reports.

private fun colorOf(categoryId: String): Color =
    if (categoryId == Reports.OTHER) Color(0xFFBDBDBD)
    else Color(android.graphics.Color.parseColor(DefaultCategories.byId[categoryId]?.colorHex ?: "#607D8B"))

private fun labelOf(categoryId: String) =
    if (categoryId == Reports.OTHER) "Everything else" else DefaultCategories.byId[categoryId]?.name ?: categoryId

/** Spending by category as a donut with a legend. */
@Composable
fun CategoryDonut(slices: List<Slice>, modifier: Modifier = Modifier) {
    if (slices.isEmpty()) {
        Text("No spending this month yet", modifier)
        return
    }
    val description = slices.joinToString { "${labelOf(it.categoryId)} ${it.percent}%" }
    Row(modifier.semantics { contentDescription = description }, verticalAlignment = Alignment.CenterVertically) {
        Canvas(Modifier.size(140.dp)) {
            val stroke = size.minDimension * 0.18f
            val arcSize = Size(size.minDimension - stroke, size.minDimension - stroke)
            var start = -90f
            for (s in slices) {
                val sweep = 360f * s.tenthsOfPercent / 1000f
                drawArc(colorOf(s.categoryId), start, sweep, useCenter = false,
                    topLeft = Offset(stroke / 2, stroke / 2), size = arcSize, style = Stroke(width = stroke))
                start += sweep
            }
        }
        Spacer(Modifier.width(16.dp))
        Column {
            for (s in slices) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Canvas(Modifier.size(10.dp)) { drawCircle(colorOf(s.categoryId)) }
                    Spacer(Modifier.width(6.dp))
                    Text("${labelOf(s.categoryId)}  ${s.percent}%", style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

/** Income and spending side by side for each month, oldest on the left. */
@Composable
fun TrendBars(months: List<MonthSummary>, modifier: Modifier = Modifier) {
    val max = months.maxOfOrNull { maxOf(it.income.minor, it.expense.minor) }?.coerceAtLeast(1) ?: 1
    val income = Color(0xFF43A047)
    val spend = Color(0xFFE53935)
    Column(modifier) {
        Canvas(Modifier.fillMaxWidth().height(160.dp).semantics {
            contentDescription = months.joinToString { "${it.month}: in ${it.income.format()}, out ${it.expense.format()}" }
        }) {
            val group = size.width / months.size
            val bar = group * 0.32f
            months.forEachIndexed { i, m ->
                val x = i * group + group * 0.15f
                val hIn = size.height * m.income.minor / max
                val hOut = size.height * m.expense.minor / max
                drawRect(income, Offset(x, size.height - hIn), Size(bar, hIn))
                drawRect(spend, Offset(x + bar + group * 0.06f, size.height - hOut), Size(bar, hOut))
            }
        }
        Row(Modifier.fillMaxWidth().padding(top = 4.dp)) {
            for (m in months) {
                Text(m.month.month.name.take(3).lowercase().replaceFirstChar { it.uppercase() },
                    Modifier.weight(1f), style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}
