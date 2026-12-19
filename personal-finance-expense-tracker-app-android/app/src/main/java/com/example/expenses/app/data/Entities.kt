// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import com.example.expenses.core.budget.Budget
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.recurring.Frequency
import com.example.expenses.core.recurring.RecurringRule
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.YearMonth

/** Amounts are stored as minor units (paise) in a Long column, never as REAL. */
@Entity(tableName = "transactions", indices = [Index("date"), Index("categoryId"), Index("recurringId")])
data class TransactionEntity(
    @PrimaryKey val id: String,
    val date: LocalDate,
    val amountMinor: Long,
    val kind: Kind,
    val categoryId: String,
    val payee: String,
    val note: String,
    val recurringId: String?,
) {
    fun toModel() = Transaction(id, date, Money(amountMinor), kind, categoryId, payee, note, recurringId)

    companion object {
        fun from(t: Transaction) = TransactionEntity(t.id, t.date, t.amount.minor, t.kind, t.categoryId, t.payee, t.note, t.recurringId)
    }
}

@Entity(tableName = "budgets")
data class BudgetEntity(
    @PrimaryKey val categoryId: String,
    val limitMinor: Long,
    val rollover: Boolean,
    val startMonth: String, // "2025-07"
) {
    fun toModel() = Budget(categoryId, Money(limitMinor), rollover, YearMonth.parse(startMonth))

    companion object {
        fun from(b: Budget) = BudgetEntity(b.categoryId, b.monthlyLimit.minor, b.rollover, b.startMonth.toString())
    }
}

@Entity(tableName = "recurring_rules")
data class RecurringRuleEntity(
    @PrimaryKey val id: String,
    val amountMinor: Long,
    val kind: Kind,
    val categoryId: String,
    val payee: String,
    /** "M" monthly or "W" weekly. */
    val frequency: String,
    /** Day of month (1-31) for monthly, ISO day of week (1-7) for weekly. */
    val day: Int,
    val every: Int,
    val start: LocalDate,
    val end: LocalDate?,
) {
    fun toModel() = RecurringRule(
        id, Money(amountMinor), kind, categoryId, payee,
        if (frequency == "W") Frequency.Weekly(DayOfWeek.of(day), every) else Frequency.Monthly(day, every),
        start, end,
    )

    companion object {
        fun from(r: RecurringRule) = when (val f = r.frequency) {
            is Frequency.Monthly -> RecurringRuleEntity(r.id, r.amount.minor, r.kind, r.categoryId, r.payee, "M", f.day, f.everyMonths, r.start, r.end)
            is Frequency.Weekly -> RecurringRuleEntity(r.id, r.amount.minor, r.kind, r.categoryId, r.payee, "W", f.dayOfWeek.value, f.everyWeeks, r.start, r.end)
        }
    }
}

/** A generated recurring entry the user deleted; it must not come back. */
@Entity(tableName = "skipped_occurrences")
data class SkippedOccurrenceEntity(@PrimaryKey val transactionId: String)

/** Category the user chose for a payee, so the next suggestion is right. */
@Entity(tableName = "learned_payees")
data class LearnedPayeeEntity(@PrimaryKey val normalisedPayee: String, val categoryId: String)
