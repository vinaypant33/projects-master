package com.example.expenses.core

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.recurring.Frequency
import com.example.expenses.core.recurring.RecurringRule
import com.example.expenses.core.recurring.Schedules
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.DayOfWeek
import java.time.LocalDate

class RecurringTest {
    private fun d(s: String) = LocalDate.parse(s)
    private val rent = RecurringRule("rent", Money.of(18_000), Kind.EXPENSE, "rent", "Landlord",
        Frequency.Monthly(31), start = d("2024-01-31"))

    @Test
    fun `month end clamps but returns to the 31st`() {
        val dates = Schedules.occurrences(rent, d("2024-01-01"), d("2024-04-30"))
        assertEquals(listOf(d("2024-01-31"), d("2024-02-29"), d("2024-03-31"), d("2024-04-30")), dates)
    }

    @Test
    fun `quarterly and weekly schedules`() {
        val insurance = rent.copy(id = "ins", frequency = Frequency.Monthly(15, everyMonths = 3), start = d("2025-01-15"))
        assertEquals(listOf(d("2025-01-15"), d("2025-04-15"), d("2025-07-15"), d("2025-10-15")),
            Schedules.occurrences(insurance, d("2025-01-01"), d("2025-12-31")))
        val milk = rent.copy(id = "milk", frequency = Frequency.Weekly(DayOfWeek.SUNDAY, 2), start = d("2025-07-01"))
        assertEquals(listOf(d("2025-07-06"), d("2025-07-20"), d("2025-08-03")),
            Schedules.occurrences(milk, d("2025-07-01"), d("2025-08-09")))
    }

    @Test
    fun `end date stops the rule`() {
        val ended = rent.copy(end = d("2024-02-15"))
        assertEquals(listOf(d("2024-01-31")), Schedules.occurrences(ended, d("2024-01-01"), d("2024-12-31")))
    }

    @Test
    fun `due entries are generated once and skipped ones stay deleted`() {
        val first = Schedules.due(listOf(rent), emptyList(), today = d("2024-03-31"))
        assertEquals(3, first.size)
        assertTrue(first.all { it.recurringId == "rent" && it.amount == Money.of(18_000) })
        assertTrue(Schedules.due(listOf(rent), first, today = d("2024-03-31")).isEmpty())
        val skipFeb = setOf(Schedules.transactionId(rent, d("2024-02-29")))
        val again = Schedules.due(listOf(rent), first.filterNot { it.id in skipFeb }, d("2024-04-30"), skipFeb)
        assertEquals(listOf(d("2024-04-30")), again.map { it.date })
    }

    @Test
    fun `upcoming lists bills in date order`() {
        val netflix = rent.copy(id = "nf", amount = Money.of(649), categoryId = "subscriptions", frequency = Frequency.Monthly(5))
        val up = Schedules.upcoming(listOf(rent, netflix), d("2024-05-01"), d("2024-05-31"))
        assertEquals(listOf("nf", "rent"), up.map { it.second.id })
    }
}
