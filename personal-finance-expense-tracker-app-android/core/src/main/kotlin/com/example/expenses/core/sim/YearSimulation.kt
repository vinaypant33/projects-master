package com.example.expenses.core.sim

import com.example.expenses.core.budget.Budget
import com.example.expenses.core.budget.BudgetCalculator
import com.example.expenses.core.budget.BudgetLevel
import com.example.expenses.core.categorize.Categorizer
import com.example.expenses.core.io.Csv
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.recurring.Frequency
import com.example.expenses.core.recurring.RecurringRule
import com.example.expenses.core.recurring.Schedules
import com.example.expenses.core.report.Reports
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.YearMonth
import kotlin.random.Random

/** A synthetic person's year of spending; [trueCategory] is what a careful human would file it under. */
class SyntheticYear(seed: Int = 11, val year: Int = 2025) {
    private val rnd = Random(seed)
    val trueCategory = HashMap<String, String>()

    val recurring = listOf(
        RecurringRule("salary", Money.of(85_000), Kind.INCOME, "salary", "ACME PAYROLL", Frequency.Monthly(1), LocalDate.of(year, 1, 1)),
        RecurringRule("rent", Money.of(22_000), Kind.EXPENSE, "rent", "Landlord rent transfer", Frequency.Monthly(5), LocalDate.of(year, 1, 5)),
        RecurringRule("netflix", Money.of(649), Kind.EXPENSE, "subscriptions", "NETFLIX.COM", Frequency.Monthly(12), LocalDate.of(year, 1, 12)),
        RecurringRule("broadband", Money.of(999), Kind.EXPENSE, "utilities", "ACT Broadband", Frequency.Monthly(18), LocalDate.of(year, 1, 18)),
        RecurringRule("milk", Money.of(420), Kind.EXPENSE, "groceries", "Milk subscription", Frequency.Weekly(DayOfWeek.SUNDAY), LocalDate.of(year, 1, 1)),
    )

    // (true category, payee choices, min, max rupees, chance per day)
    private val habits = listOf(
        Triple("groceries", listOf("BIGBASKET ORDER", "DMART RT NAGAR", "Ravi Kirana Store", "HOPCOMS", "Namdhari Fresh"), 150 to 2_400) to 0.30,
        Triple("dining", listOf("SWIGGY*ORDER", "ZOMATO ORDER", "Third Wave Coffee", "Meghana Foods", "Udupi Upahar", "Truffles"), 120 to 1_800) to 0.35,
        Triple("transport", listOf("UBER TRIP", "OLA RIDE", "BMRCL METRO", "HP PETROL PUMP", "RAPIDO", "Namma Yatri"), 40 to 900) to 0.40,
        Triple("shopping", listOf("AMAZON SELLER", "FLIPKART", "MYNTRA", "Decathlon", "Nykaa", "Croma"), 300 to 6_000) to 0.06,
        Triple("entertainment", listOf("PVR CINEMAS", "BookMyShow", "Steam games"), 200 to 1_500) to 0.04,
        Triple("health", listOf("Apollo Pharmacy", "MedPlus", "Dr Rao clinic", "Cult.fit"), 150 to 2_000) to 0.04,
        Triple("utilities", listOf("BESCOM ELECTRICITY", "Airtel mobile recharge", "Indane gas", "BWSSB"), 300 to 2_200) to 0.03,
        Triple("other", listOf("Gift for Ananya", "Temple donation", "Haircut Looks Salon", "UPI to Suresh"), 100 to 3_000) to 0.05,
    )

    fun transactions(): List<Transaction> {
        val out = mutableListOf<Transaction>()
        val start = LocalDate.of(year, 1, 1)
        val end = LocalDate.of(year, 12, 31)
        out += Schedules.due(recurring, emptyList(), end)
        out.forEach { trueCategory[it.id] = it.categoryId }
        var n = 0
        var d = start
        while (d <= end) {
            val festive = d.monthValue in 10..11
            for ((habit, chance) in habits) {
                val (cat, payees, range) = habit
                val p = if (cat == "shopping" && festive) chance * 3 else chance
                if (rnd.nextDouble() < p) {
                    val base = payees[rnd.nextInt(payees.size)]
                    val payee = if (base.endsWith("ORDER") || base.endsWith("TRIP") || base.endsWith("RIDE")) "$base ${rnd.nextInt(1000, 9999)}" else base
                    val t = Transaction("s${++n}", d, Money.of(rnd.nextLong(range.first.toLong(), range.second.toLong())),
                        Kind.EXPENSE, "unfiled", payee)
                    out += t
                    trueCategory[t.id] = cat
                }
            }
            if (d == LocalDate.of(year, 8, 14)) { // one bad month: a hospital bill
                out += Transaction("s${++n}", d, Money.of(38_500), Kind.EXPENSE, "unfiled", "Manipal Hospital").also { trueCategory[it.id] = "health" }
            }
            if (d.dayOfMonth == 28 && d.monthValue % 3 == 0) {
                out += Transaction("s${++n}", d, Money.of(rnd.nextLong(400, 1_200)), Kind.INCOME, "unfiled", "SB interest credit")
                    .also { trueCategory[it.id] = "other-income" }
            }
            d = d.plusDays(1)
        }
        return out.sortedBy { it.date }
    }
}

fun main(args: Array<String>) {
    val sim = SyntheticYear(seed = args.firstOrNull()?.toInt() ?: 11)
    val raw = sim.transactions()

    // 1. auto-categorisation as the user enters things through the year; they correct wrong guesses,
    //    and the app learns each correction for that payee
    val categorizer = Categorizer()
    var right = 0
    var rightFirstHalf = 0
    var firstHalf = 0
    val filed = raw.map { t ->
        val truth = sim.trueCategory.getValue(t.id)
        if (t.recurringId != null) return@map t
        val guess = categorizer.suggest(t.payee, kind = t.kind).categoryId
        val hit = guess == truth
        if (hit) right++
        if (t.date.monthValue <= 6) { firstHalf++; if (hit) rightFirstHalf++ }
        if (!hit) categorizer.learn(t.payee, truth)
        t.copy(categoryId = truth)
    }
    val entered = raw.count { it.recurringId == null }
    println("Transactions: ${filed.size} (${filed.size - entered} from recurring rules)")
    println("Category suggestions right: %d of %d (%.1f%%); Jan-Jun %.1f%%, Jul-Dec %.1f%%; payees learned %d".format(
        right, entered, 100.0 * right / entered, 100.0 * rightFirstHalf / firstHalf,
        100.0 * (right - rightFirstHalf) / (entered - firstHalf), categorizer.learnedCount()))

    // 2. budgets and monthly figures
    val start = YearMonth.of(sim.year, 1)
    val budgets = listOf(
        Budget("groceries", Money.of(13_000), rollover = true, startMonth = start),
        Budget("dining", Money.of(11_000), startMonth = start),
        Budget("transport", Money.of(5_500), startMonth = start),
        Budget("shopping", Money.of(6_000), rollover = true, startMonth = start),
        Budget("entertainment", Money.of(2_000), startMonth = start),
    )
    val calc = BudgetCalculator()
    val yearEnd = LocalDate.of(sim.year, 12, 31)
    println("\nmonth     income    expense   savings  over budget")
    for (m in 0 until 12) {
        val month = start.plusMonths(m.toLong())
        val s = Reports.summary(month, filed)
        val over = calc.overview(budgets, month, filed, yearEnd).overBudget.joinToString(",") { it.budget.categoryId }
        println("%s %10s %10s %7.1f%%  %s".format(month, s.income.format(), s.expense.format(), 100 * s.savingsRate, over.ifEmpty { "-" }))
    }
    val months = (0 until 12).map { start.plusMonths(it.toLong()) }
    val overCount = months.sumOf { m -> calc.overview(budgets, m, filed, yearEnd).overBudget.size }
    println("budget-months over limit: $overCount of ${12 * budgets.size}")

    // 3. where the money went
    val income = months.map { Reports.summary(it, filed).income }.fold(Money.ZERO) { a, b -> a + b }
    val expense = months.map { Reports.summary(it, filed).expense }.fold(Money.ZERO) { a, b -> a + b }
    println("\nYear: income %s, spending %s, savings rate %.1f%%".format(income.format(), expense.format(),
        100 * (income - expense).ratioOf(income)))
    val yearly = filed.map { it.copy(date = LocalDate.of(sim.year, 1, 1)) } // one bucket for the year
    for (slice in Reports.breakdown(start, yearly, top = 6)) {
        println("  %-14s %12s  %5.1f%%".format(slice.categoryId, slice.amount.format(), slice.percent))
    }

    // 4. export / import round trip
    val csv = Csv.export(filed)
    val back = Csv.readExport(csv)
    println("\nCSV export: %d bytes, round trip identical: %s".format(csv.length, back == filed.sortedBy { it.date }))
}
