package com.example.expenses.core

import com.example.expenses.core.io.Csv
import com.example.expenses.core.io.StatementImporter
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate

class CsvTest {
    @Test
    fun `parser handles quotes commas and newlines`() {
        val rows = Csv.parse("a,\"b, c\",\"say \"\"hi\"\"\"\r\n\"multi\nline\",2,3\n\n")
        assertEquals(listOf(listOf("a", "b, c", "say \"hi\""), listOf("multi\nline", "2", "3")), rows)
    }

    @Test
    fun `export then read gives the same transactions`() {
        val txs = listOf(
            Transaction("1", LocalDate.of(2025, 7, 2), Money.parse("1,250.50"), Kind.EXPENSE, "dining", "Cafe, Indiranagar", "team \"lunch\""),
            Transaction("2", LocalDate.of(2025, 7, 1), Money.of(80_000), Kind.INCOME, "salary", "ACME", recurringId = "salary"),
        )
        assertEquals(txs.sortedBy { it.date }, Csv.readExport(Csv.export(txs)))
    }

    @Test
    fun `old exports without the recurring column still load`() {
        val t = Csv.readExport("id,date,kind,amount,category,payee,note\n1,2025-07-01,EXPENSE,10.00,dining,Cafe,\n").single()
        assertEquals(null, t.recurringId)
        assertEquals(Money.of(10), t.amount)
    }

    private val statement = """
        Txn Date,Narration,Withdrawal Amt,Deposit Amt,Closing Balance
        01/07/2025,ACME PAYROLL JUL,,"85,000.00","1,20,000.00"
        02/07/2025,SWIGGY*ORDER 8812,412.00,,"1,19,588.00"
        03/07/2025,BESCOM ELECTRICITY,1840.00,,
        31/06/2025,BAD DATE ROW,100.00,,
        04/07/2025,BOTH SIDES,10.00,10.00,
        05/07/2025,UBER TRIP 7781,abc,,
    """.trimIndent()

    @Test
    fun `statement import maps columns, suggests categories and reports bad rows`() {
        val r = StatementImporter().import(statement)
        assertEquals(listOf("salary", "dining", "utilities"), r.transactions.map { it.categoryId })
        assertEquals(Kind.INCOME, r.transactions[0].kind)
        assertEquals(Money.of(85_000), r.transactions[0].amount)
        assertEquals(listOf(5, 6, 7), r.issues.map { it.line })
        assertEquals("unreadable date '31/06/2025'", r.issues[0].message)
    }

    @Test
    fun `rows already in the app are set aside as duplicates`() {
        val existing = listOf(Transaction("x", LocalDate.of(2025, 7, 2), Money.of(412), Kind.EXPENSE, "dining", "Swiggy order 1234"))
        val r = StatementImporter().import(statement, existing)
        assertEquals(1, r.duplicates.size)
        assertEquals(2, r.transactions.size)
    }

    @Test
    fun `missing columns are reported`() {
        assertEquals("need Date, Description and Debit/Credit columns", StatementImporter().import("a,b\n1,2").issues.single().message)
    }
}
