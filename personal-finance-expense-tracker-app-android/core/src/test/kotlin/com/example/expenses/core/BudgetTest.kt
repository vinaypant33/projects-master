package com.example.expenses.core

import com.example.expenses.core.budget.Budget
import com.example.expenses.core.budget.BudgetCalculator
import com.example.expenses.core.budget.BudgetLevel
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate
import java.time.YearMonth

class BudgetTest {
    private val july = YearMonth.of(2025, 7)
    private val calc = BudgetCalculator()
    private var n = 0

    private fun spend(day: Int, rupees: Long, cat: String = "dining", month: YearMonth = july) =
        Transaction("t${++n}", month.atDay(day), Money.of(rupees), Kind.EXPENSE, cat)

    private val dining = Budget("dining", Money.of(6_000), startMonth = july)

    @Test
    fun `spent counts only this category and month`() {
        val txs = listOf(spend(1, 500), spend(2, 700), spend(3, 900, "transport"), spend(1, 400, month = july.plusMonths(1)))
        assertEquals(Money.of(1_200), calc.spent("dining", july, txs))
    }

    @Test
    fun `pace projection flags overspending before it happens`() {
        // 3,000 by the 10th of a 31-day month projects to 9,300 against 6,000
        val txs = listOf(spend(3, 1_000), spend(7, 1_000), spend(10, 1_000))
        val s = calc.status(dining, july, txs, today = july.atDay(10))
        assertEquals(Money.of(9_300), s.projected)
        assertEquals(BudgetLevel.ON_PACE_TO_OVERSPEND, s.level)
        // 3,000 left over 22 days including today
        assertEquals(Money(300_000 / 22), s.safeDailySpend)
    }

    @Test
    fun `warning at 80 percent and over above the limit`() {
        val warn = calc.status(dining, july, listOf(spend(2, 5_000)), today = july.atDay(31))
        assertEquals(BudgetLevel.WARNING, warn.level)
        val over = calc.status(dining, july, listOf(spend(2, 6_500)), today = july.atDay(31))
        assertEquals(BudgetLevel.OVER, over.level)
        assertEquals(Money.of(-500), over.remaining)
        assertEquals(Money.ZERO, over.safeDailySpend)
    }

    @Test
    fun `past month uses final figures`() {
        val s = calc.status(dining, july, listOf(spend(2, 1_000)), today = LocalDate.of(2025, 9, 1))
        assertEquals(s.spent, s.projected)
        assertEquals(BudgetLevel.OK, s.level)
    }

    @Test
    fun `rollover carries unspent money and overspend forward`() {
        val roll = dining.copy(rollover = true)
        val aug = july.plusMonths(1)
        val sep = july.plusMonths(2)
        val txs = listOf(spend(5, 4_000), spend(5, 7_500, month = aug)) // July +2,000, August -1,500
        assertEquals(Money.of(2_000), calc.carryInto(roll, aug, txs))
        assertEquals(Money.of(500), calc.carryInto(roll, sep, txs))
        assertEquals(Money.of(6_500), calc.status(roll, sep, txs, sep.atDay(1)).available)
        assertEquals(Money.ZERO, calc.carryInto(dining, sep, txs)) // no rollover
    }

    @Test
    fun `overview totals budgeted and unbudgeted spending`() {
        val txs = listOf(spend(2, 1_000), spend(3, 250, "shopping"))
        val o = calc.overview(listOf(dining), july, txs, july.atDay(31))
        assertEquals(Money.of(250), o.unbudgetedSpent)
        assertEquals(Money.of(1_250), o.totalSpent)
    }
}
