package com.example.expenses.core.report

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.model.sum
import java.time.YearMonth

data class MonthSummary(val month: YearMonth, val income: Money, val expense: Money) {
    val net: Money get() = income - expense
    /** Share of income kept; negative when spending exceeded income. */
    val savingsRate: Double get() = net.ratioOf(income)
}

/** One slice of the spending donut. [tenthsOfPercent] add up to exactly 1000 across slices. */
data class Slice(val categoryId: String, val amount: Money, val tenthsOfPercent: Int) {
    val percent: Double get() = tenthsOfPercent / 10.0
}

data class CategoryChange(val categoryId: String, val previous: Money, val current: Money) {
    val change: Money get() = current - previous
}

/** Numbers behind the charts. Everything is computed from the transaction list, nothing is stored. */
object Reports {
    const val OTHER = "_other"

    private fun inMonth(t: Transaction, m: YearMonth) = YearMonth.from(t.date) == m

    fun summary(month: YearMonth, txs: List<Transaction>): MonthSummary {
        val m = txs.filter { inMonth(it, month) }
        return MonthSummary(month, m.filter { it.kind == Kind.INCOME }.map { it.amount }.sum(),
            m.filter { it.kind == Kind.EXPENSE }.map { it.amount }.sum())
    }

    /** Spending by category, biggest first; categories beyond [top] are merged into [OTHER]. */
    fun breakdown(month: YearMonth, txs: List<Transaction>, top: Int = 6): List<Slice> {
        val byCat = txs.filter { it.kind == Kind.EXPENSE && inMonth(it, month) }
            .groupBy { it.categoryId }
            .mapValues { (_, v) -> v.map { it.amount }.sum() }
            .entries.sortedWith(compareByDescending<Map.Entry<String, Money>> { it.value }.thenBy { it.key })
        if (byCat.isEmpty()) return emptyList()
        val shown = byCat.take(top).map { it.key to it.value }
        val rest = byCat.drop(top).map { it.value }.sum()
        val parts = if (rest.minor > 0) shown + (OTHER to rest) else shown
        val shares = largestRemainder(parts.map { it.second.minor }, 1000)
        return parts.mapIndexed { i, (cat, amt) -> Slice(cat, amt, shares[i]) }
    }

    /** Income and spending for the [months] months ending at [end], oldest first, empty months included. */
    fun trend(end: YearMonth, months: Int, txs: List<Transaction>): List<MonthSummary> =
        (months - 1 downTo 0).map { summary(end.minusMonths(it.toLong()), txs) }

    /** Simple moving average; the first window-1 points average what is available. */
    fun movingAverage(values: List<Money>, window: Int): List<Money> {
        require(window >= 1)
        return values.indices.map { i ->
            val slice = values.subList(maxOf(0, i - window + 1), i + 1)
            Money(Math.round(slice.sumOf { it.minor }.toDouble() / slice.size))
        }
    }

    /** Running total of spending for each day of the month (for the "spent so far vs budget" line). */
    fun cumulativeDaily(month: YearMonth, txs: List<Transaction>, categoryId: String? = null): List<Money> {
        val perDay = LongArray(month.lengthOfMonth())
        txs.filter { it.kind == Kind.EXPENSE && inMonth(it, month) && (categoryId == null || it.categoryId == categoryId) }
            .forEach { perDay[it.date.dayOfMonth - 1] += it.amount.minor }
        var run = 0L
        return perDay.map { run += it; Money(run) }
    }

    /** Categories whose spending changed most against the previous month. */
    fun biggestChanges(month: YearMonth, txs: List<Transaction>, count: Int = 3): List<CategoryChange> {
        fun totals(m: YearMonth) = txs.filter { it.kind == Kind.EXPENSE && inMonth(it, m) }
            .groupBy { it.categoryId }.mapValues { (_, v) -> v.map { it.amount }.sum() }
        val now = totals(month)
        val before = totals(month.minusMonths(1))
        return (now.keys + before.keys).map { CategoryChange(it, before[it] ?: Money.ZERO, now[it] ?: Money.ZERO) }
            .sortedByDescending { kotlin.math.abs(it.change.minor) }
            .take(count)
    }

    /**
     * Splits [total] units in proportion to [weights] so the parts are whole
     * numbers that add up to exactly [total] (no 99.9% donuts).
     */
    fun largestRemainder(weights: List<Long>, total: Int): List<Int> {
        val sum = weights.sum()
        if (sum <= 0) return weights.map { 0 }
        val exact = weights.map { it.toDouble() * total / sum }
        val floors = exact.map { kotlin.math.floor(it).toInt() }.toMutableList()
        var left = total - floors.sum()
        for (i in exact.indices.sortedByDescending { exact[it] - floors[it] }) {
            if (left == 0) break
            floors[i]++
            left--
        }
        return floors
    }
}
