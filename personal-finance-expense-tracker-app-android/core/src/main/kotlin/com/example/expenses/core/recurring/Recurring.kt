package com.example.expenses.core.recurring

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.YearMonth
import java.time.temporal.TemporalAdjusters

sealed interface Frequency {
    /** On [day] of every [everyMonths] months; days past the month's end fall on its last day. */
    data class Monthly(val day: Int, val everyMonths: Int = 1) : Frequency {
        init {
            require(day in 1..31 && everyMonths >= 1)
        }
    }

    data class Weekly(val dayOfWeek: DayOfWeek, val everyWeeks: Int = 1) : Frequency {
        init {
            require(everyWeeks >= 1)
        }
    }
}

/** Rent, salary, subscriptions: entries that repeat on a schedule. */
data class RecurringRule(
    val id: String,
    val amount: Money,
    val kind: Kind,
    val categoryId: String,
    val payee: String,
    val frequency: Frequency,
    val start: LocalDate,
    val end: LocalDate? = null,
)

object Schedules {
    /** Dates the rule falls on within [from]..[to], inclusive. */
    fun occurrences(rule: RecurringRule, from: LocalDate, to: LocalDate): List<LocalDate> {
        val last = minOf(to, rule.end ?: to)
        val out = mutableListOf<LocalDate>()
        when (val f = rule.frequency) {
            is Frequency.Monthly -> {
                // always step from the start month and clamp each time, so 31 Jan -> 28 Feb -> 31 Mar
                var month = YearMonth.from(rule.start)
                while (true) {
                    val date = month.atDay(minOf(f.day, month.lengthOfMonth()))
                    if (date > last) break
                    if (date >= rule.start && date >= from) out.add(date)
                    month = month.plusMonths(f.everyMonths.toLong())
                }
            }
            is Frequency.Weekly -> {
                var date = rule.start.with(TemporalAdjusters.nextOrSame(f.dayOfWeek))
                while (date <= last) {
                    if (date >= from) out.add(date)
                    date = date.plusWeeks(f.everyWeeks.toLong())
                }
            }
        }
        return out
    }

    fun transactionId(rule: RecurringRule, date: LocalDate) = "rec-${rule.id}-$date"

    /**
     * Entries due up to [today] that are not in [existing] yet. Running it again
     * creates nothing new, so it is safe to call on every app start; a deleted
     * occurrence is not re-created if its id is in [skipped].
     */
    fun due(rules: List<RecurringRule>, existing: Collection<Transaction>, today: LocalDate,
            skipped: Set<String> = emptySet()): List<Transaction> {
        val have = existing.mapTo(HashSet()) { it.id }
        return rules.flatMap { rule ->
            occurrences(rule, rule.start, today).mapNotNull { date ->
                val id = transactionId(rule, date)
                if (id in have || id in skipped) null
                else Transaction(id, date, rule.amount, rule.kind, rule.categoryId, rule.payee, recurringId = rule.id)
            }
        }.sortedBy { it.date }
    }

    /** What the user should expect in a coming period (bills due before payday, etc.). */
    fun upcoming(rules: List<RecurringRule>, from: LocalDate, to: LocalDate): List<Pair<LocalDate, RecurringRule>> =
        rules.flatMap { r -> occurrences(r, from, to).map { it to r } }.sortedBy { it.first }
}
