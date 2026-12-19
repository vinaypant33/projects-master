package com.example.expenses.core.budget

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.model.sum
import java.time.LocalDate
import java.time.YearMonth

/** A monthly spending limit for one category. With [rollover], unspent money (or overspend) carries into next month. */
data class Budget(val categoryId: String, val monthlyLimit: Money, val rollover: Boolean = false, val startMonth: YearMonth) {
    init {
        require(monthlyLimit.minor > 0) { "a budget limit must be positive" }
    }
}

enum class BudgetLevel { OK, WARNING, ON_PACE_TO_OVERSPEND, OVER }

data class BudgetStatus(
    val budget: Budget,
    val month: YearMonth,
    /** Limit plus anything carried over from earlier months. */
    val available: Money,
    val carriedOver: Money,
    val spent: Money,
    /** Spending projected to month end at the current daily rate (equals [spent] for past months). */
    val projected: Money,
    val level: BudgetLevel,
    /** What can still be spent per remaining day without going over (zero when over). */
    val safeDailySpend: Money,
) {
    val remaining: Money get() = available - spent
    val usedFraction: Double get() = spent.ratioOf(available)
}

/**
 * Budget arithmetic. "Today" is passed in, so the same code serves the
 * current month (with pace and projection) and past months (final figures).
 */
class BudgetCalculator(private val warnAt: Double = 0.8) {

    fun spent(categoryId: String, month: YearMonth, transactions: List<Transaction>): Money =
        transactions.filter { it.kind == Kind.EXPENSE && it.categoryId == categoryId && YearMonth.from(it.date) == month }
            .map { it.amount }.sum()

    /** Carry into [month]: the running sum of (limit - spent) over earlier months since the budget started. */
    fun carryInto(budget: Budget, month: YearMonth, transactions: List<Transaction>): Money {
        if (!budget.rollover) return Money.ZERO
        var carry = Money.ZERO
        var m = budget.startMonth
        while (m < month) {
            carry = carry + budget.monthlyLimit - spent(budget.categoryId, m, transactions)
            m = m.plusMonths(1)
        }
        return carry
    }

    fun status(budget: Budget, month: YearMonth, transactions: List<Transaction>, today: LocalDate): BudgetStatus {
        val carry = carryInto(budget, month, transactions)
        val available = budget.monthlyLimit + carry
        val spent = spent(budget.categoryId, month, transactions)
        val days = month.lengthOfMonth()
        val elapsed = when {
            YearMonth.from(today) > month -> days
            YearMonth.from(today) < month -> 0
            else -> today.dayOfMonth
        }
        val projected = if (elapsed in 1 until days) spent.scaled(days.toDouble() / elapsed) else spent
        val used = spent.ratioOf(available)
        val level = when {
            available.minor <= 0 || spent > available -> BudgetLevel.OVER
            elapsed < days && projected > available -> BudgetLevel.ON_PACE_TO_OVERSPEND
            used >= warnAt -> BudgetLevel.WARNING
            else -> BudgetLevel.OK
        }
        val daysLeft = days - elapsed + if (elapsed in 1 until days) 1 else 0 // today still counts
        val remaining = available - spent
        val safe = if (remaining.minor <= 0 || daysLeft <= 0) Money.ZERO else Money(remaining.minor / daysLeft)
        return BudgetStatus(budget, month, available, carry, spent, projected, level, safe)
    }

    data class MonthOverview(val statuses: List<BudgetStatus>, val unbudgetedSpent: Money) {
        val totalAvailable: Money get() = statuses.map { it.available }.sum()
        val totalSpent: Money get() = statuses.map { it.spent }.sum() + unbudgetedSpent
        val overBudget: List<BudgetStatus> get() = statuses.filter { it.level == BudgetLevel.OVER }
    }

    fun overview(budgets: List<Budget>, month: YearMonth, transactions: List<Transaction>, today: LocalDate): MonthOverview {
        val budgeted = budgets.map { it.categoryId }.toSet()
        val unbudgeted = transactions.filter {
            it.kind == Kind.EXPENSE && YearMonth.from(it.date) == month && it.categoryId !in budgeted
        }.map { it.amount }.sum()
        return MonthOverview(budgets.map { status(it, month, transactions, today) }, unbudgeted)
    }
}
