package com.example.expenses.core

import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.model.sum
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class MoneyTest {
    @Test
    fun `parses common written amounts`() {
        assertEquals(Money(123450), Money.parse("1,234.50"))
        assertEquals(Money(123450), Money.parse("₹ 1,234.5"))
        assertEquals(Money(-9900), Money.parse("-99"))
        assertThrows(IllegalArgumentException::class.java) { Money.parse("12.345") }
        assertThrows(IllegalArgumentException::class.java) { Money.parse("abc") }
    }

    @Test
    fun `formats with indian grouping`() {
        assertEquals("12,34,567.89", Money(123456789).format())
        assertEquals("999.00", Money.of(999).format())
        assertEquals("-1,000.05", Money(-100005).format())
        assertEquals("0.07", Money(7).format())
    }

    @Test
    fun `sums exactly where doubles drift`() {
        val tenPaise = List(1000) { Money(10) }
        assertEquals(Money(10_000), tenPaise.sum())
        assertEquals(Money(3333), Money(10_000).scaled(1.0 / 3))
        assertEquals(0.25, Money(25).ratioOf(Money(100)), 1e-12)
        assertEquals(0.0, Money(25).ratioOf(Money.ZERO), 0.0)
    }

    @Test
    fun `transactions keep positive amounts and expose a signed value`() {
        val t = Transaction("t1", LocalDate.of(2025, 7, 1), Money.of(500), Kind.EXPENSE, "dining")
        assertEquals(Money.of(-500), t.signed)
        assertThrows(IllegalArgumentException::class.java) {
            Transaction("t2", LocalDate.of(2025, 7, 1), Money.of(-5), Kind.EXPENSE, "dining")
        }
    }
}
