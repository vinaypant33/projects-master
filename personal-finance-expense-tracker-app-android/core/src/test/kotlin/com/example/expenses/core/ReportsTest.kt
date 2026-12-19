package com.example.expenses.core

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.report.Reports
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.YearMonth

class ReportsTest {
    private val july = YearMonth.of(2025, 7)
    private var n = 0
    private fun tx(rupees: Long, cat: String, kind: Kind = Kind.EXPENSE, day: Int = 5, month: YearMonth = july) =
        Transaction("t${++n}", month.atDay(day), Money.of(rupees), kind, cat)

    @Test
    fun `month summary and savings rate`() {
        val s = Reports.summary(july, listOf(tx(80_000, "salary", Kind.INCOME), tx(20_000, "rent"), tx(12_000, "groceries"),
            tx(5_000, "dining", month = july.plusMonths(1))))
        assertEquals(Money.of(32_000), s.expense)
        assertEquals(Money.of(48_000), s.net)
        assertEquals(0.6, s.savingsRate, 1e-9)
    }

    @Test
    fun `breakdown merges small categories and percentages add to 100`() {
        val txs = listOf(tx(1_000, "a"), tx(1_000, "b"), tx(1_000, "c"), tx(10, "d"), tx(5, "e"))
        val slices = Reports.breakdown(july, txs, top = 3)
        assertEquals(listOf("a", "b", "c", Reports.OTHER), slices.map { it.categoryId })
        assertEquals(Money.of(15), slices.last().amount)
        assertEquals(1000, slices.sumOf { it.tenthsOfPercent })
        assertEquals(listOf(332, 332, 331, 5), slices.map { it.tenthsOfPercent })
    }

    @Test
    fun `largest remainder never loses a unit`() {
        assertEquals(listOf(34, 33, 33), Reports.largestRemainder(listOf(1, 1, 1), 100))
        assertEquals(listOf(0, 0), Reports.largestRemainder(listOf(0, 0), 100))
        assertEquals(100, Reports.largestRemainder(listOf(7, 13, 29, 51, 3), 100).sum())
    }

    @Test
    fun `trend includes empty months oldest first`() {
        val txs = listOf(tx(100, "dining", month = july), tx(300, "dining", month = july.minusMonths(2)))
        val t = Reports.trend(july, 3, txs)
        assertEquals(listOf(july.minusMonths(2), july.minusMonths(1), july), t.map { it.month })
        assertEquals(listOf(Money.of(300), Money.ZERO, Money.of(100)), t.map { it.expense })
    }

    @Test
    fun `moving average and cumulative daily`() {
        val ma = Reports.movingAverage(listOf(Money(100), Money(200), Money(600)), 2)
        assertEquals(listOf(Money(100), Money(150), Money(400)), ma)
        val cum = Reports.cumulativeDaily(july, listOf(tx(10, "x", day = 1), tx(5, "x", day = 3)))
        assertEquals(31, cum.size)
        assertEquals(Money.of(10), cum[1])
        assertEquals(Money.of(15), cum[30])
    }

    @Test
    fun `biggest changes against last month`() {
        val txs = listOf(tx(1_000, "dining", month = july.minusMonths(1)), tx(4_000, "dining"),
            tx(500, "transport", month = july.minusMonths(1)), tx(450, "transport"), tx(2_000, "health"))
        val c = Reports.biggestChanges(july, txs, 2)
        assertEquals(listOf("dining", "health"), c.map { it.categoryId })
        assertEquals(Money.of(3_000), c.first().change)
    }
}
