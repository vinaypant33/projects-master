package com.example.expenses.core

import com.example.expenses.core.categorize.Categorizer
import com.example.expenses.core.categorize.Suggestion.Source
import com.example.expenses.core.model.Kind
import org.junit.Assert.assertEquals
import org.junit.Test

class CategorizerTest {
    private val c = Categorizer()

    @Test
    fun `normalising strips order numbers and punctuation`() {
        assertEquals("swiggy order", Categorizer.normalise("SWIGGY*Order #81723"))
        assertEquals("uber trip", Categorizer.normalise("UBER   TRIP 4411"))
    }

    @Test
    fun `keyword rules`() {
        assertEquals("dining", c.suggest("SWIGGY*Order 81723").categoryId)
        assertEquals("transport", c.suggest("Indian Oil", "petrol").categoryId)
        assertEquals("subscriptions", c.suggest("NETFLIX.COM").categoryId)
        assertEquals("salary", c.suggest("ACME PAYROLL JUL", kind = Kind.INCOME).categoryId)
    }

    @Test
    fun `short keywords only match whole words`() {
        // "bus" must not match "business", "gas" must not match "vegas"
        assertEquals("other", c.suggest("Business lunch voucher").categoryId)
        assertEquals("other", c.suggest("Vegas Arcade").categoryId)
    }

    @Test
    fun `longest keyword wins`() {
        assertEquals("subscriptions", c.suggest("YouTube Premium").categoryId)
    }

    @Test
    fun `learned choice beats keywords and survives changing order numbers`() {
        c.learn("AMAZON PAY*1234 groceries", "groceries")
        val s = c.suggest("AMAZON PAY*9999 groceries")
        assertEquals("groceries", s.categoryId)
        assertEquals(Source.LEARNED, s.source)
    }

    @Test
    fun `unknown falls back to a default per kind`() {
        assertEquals(Source.DEFAULT, c.suggest("Shree Traders").source)
        assertEquals("other-income", c.suggest("Shree Traders", kind = Kind.INCOME).categoryId)
    }
}
