package com.example.expenses.core.io

import com.example.expenses.core.categorize.Categorizer
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Money
import com.example.expenses.core.model.Transaction
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException
import java.time.format.ResolverStyle

object Csv {
    /** RFC 4180-style parsing: quoted fields, doubled quotes, commas and newlines inside quotes. */
    fun parse(text: String): List<List<String>> {
        val rows = mutableListOf<List<String>>()
        var row = mutableListOf<String>()
        val field = StringBuilder()
        var quoted = false
        var i = 0
        while (i < text.length) {
            val c = text[i]
            when {
                quoted && c == '"' && i + 1 < text.length && text[i + 1] == '"' -> { field.append('"'); i++ }
                c == '"' -> quoted = !quoted
                !quoted && c == ',' -> { row.add(field.toString()); field.clear() }
                !quoted && (c == '\n' || c == '\r') -> {
                    if (c == '\r' && i + 1 < text.length && text[i + 1] == '\n') i++
                    row.add(field.toString()); field.clear()
                    if (row.any { it.isNotEmpty() }) rows.add(row)
                    row = mutableListOf()
                }
                else -> field.append(c)
            }
            i++
        }
        if (field.isNotEmpty() || row.isNotEmpty()) {
            row.add(field.toString())
            if (row.any { it.isNotEmpty() }) rows.add(row)
        }
        return rows
    }

    fun quote(s: String): String = if (s.any { it == ',' || it == '"' || it == '\n' }) "\"" + s.replace("\"", "\"\"") + "\"" else s

    /** The app's own export format; [import] in reverse is [readExport]. */
    fun export(txs: List<Transaction>): String = buildString {
        appendLine("id,date,kind,amount,category,payee,note,recurring_id")
        for (t in txs.sortedBy { it.date }) {
            appendLine(listOf(t.id, t.date.toString(), t.kind.name, plain(t.amount),
                t.categoryId, t.payee, t.note, t.recurringId ?: "").joinToString(",") { quote(it) })
        }
    }

    /**
     * Reads [export] output. The recurring_id column keeps generated rent or
     * salary entries linked to their rule, so restoring a backup does not make
     * the recurring engine create them a second time. Older exports without
     * the column still load.
     */
    fun readExport(text: String): List<Transaction> = parse(text).drop(1).map { r ->
        Transaction(r[0], LocalDate.parse(r[1]), Money.parse(r[3]), Kind.valueOf(r[2]), r[4], r[5], r[6],
            recurringId = r.getOrNull(7)?.ifEmpty { null })
    }

    /** "1234.50": exact, from minor units, no grouping. */
    private fun plain(m: Money): String =
        (if (m.minor < 0) "-" else "") + "${kotlin.math.abs(m.minor) / 100}.${(kotlin.math.abs(m.minor) % 100).toString().padStart(2, '0')}"
}

data class ImportIssue(val line: Int, val message: String)

data class ImportResult(
    val transactions: List<Transaction>,
    val duplicates: List<Transaction>,
    val issues: List<ImportIssue>,
)

/**
 * Imports a bank statement CSV with columns Date, Description, Debit, Credit
 * (any order, header names matched loosely). Debits become expenses, credits
 * income; each gets a suggested category. Rows that look like ones already in
 * the app (same date, amount and payee) are set aside as duplicates.
 */
class StatementImporter(private val categorizer: Categorizer = Categorizer()) {
    // STRICT: the default resolver quietly turns 31/06 into 30/06 instead of rejecting it
    private val formats = listOf("dd/MM/uuuu", "uuuu-MM-dd", "dd-MM-uuuu", "dd MMM uuuu")
        .map { DateTimeFormatter.ofPattern(it, java.util.Locale.ENGLISH).withResolverStyle(ResolverStyle.STRICT) }

    fun import(text: String, existing: List<Transaction> = emptyList(), idPrefix: String = "imp"): ImportResult {
        val rows = Csv.parse(text)
        if (rows.isEmpty()) return ImportResult(emptyList(), emptyList(), listOf(ImportIssue(1, "file is empty")))
        val header = rows[0].map { it.trim().lowercase() }
        fun col(vararg names: String) = header.indexOfFirst { h -> names.any { h.contains(it) } }
        val iDate = col("date")
        val iDesc = col("description", "narration", "details", "particulars")
        val iDebit = col("debit", "withdrawal")
        val iCredit = col("credit", "deposit")
        if (iDate < 0 || iDesc < 0 || (iDebit < 0 && iCredit < 0)) {
            return ImportResult(emptyList(), emptyList(), listOf(ImportIssue(1, "need Date, Description and Debit/Credit columns")))
        }

        val known = existing.mapTo(HashSet()) { key(it) }
        val ok = mutableListOf<Transaction>()
        val dupes = mutableListOf<Transaction>()
        val issues = mutableListOf<ImportIssue>()
        rows.drop(1).forEachIndexed { idx, r ->
            val line = idx + 2
            fun cell(i: Int) = if (i in r.indices) r[i].trim() else ""
            val date = parseDate(cell(iDate)) ?: return@forEachIndexed issues.add(ImportIssue(line, "unreadable date '${cell(iDate)}'")).let {}
            val debit = cell(iDebit).takeIf { it.isNotEmpty() }
            val credit = cell(iCredit).takeIf { it.isNotEmpty() }
            if ((debit == null) == (credit == null)) {
                issues.add(ImportIssue(line, "expected exactly one of debit or credit"))
                return@forEachIndexed
            }
            val amount = try {
                Money.parse(debit ?: credit!!)
            } catch (e: IllegalArgumentException) {
                issues.add(ImportIssue(line, e.message ?: "bad amount"))
                return@forEachIndexed
            }
            if (amount.minor <= 0) {
                issues.add(ImportIssue(line, "amount must be positive"))
                return@forEachIndexed
            }
            val kind = if (debit != null) Kind.EXPENSE else Kind.INCOME
            val payee = cell(iDesc)
            val t = Transaction("$idPrefix-$line", date, amount, kind, categorizer.suggest(payee, kind = kind).categoryId, payee)
            if (!known.add(key(t))) dupes.add(t) else ok.add(t)
        }
        return ImportResult(ok, dupes, issues)
    }

    private fun parseDate(s: String): LocalDate? = formats.firstNotNullOfOrNull {
        try { LocalDate.parse(s, it) } catch (e: DateTimeParseException) { null }
    }

    private fun key(t: Transaction) = Triple(t.date, t.signed, Categorizer.normalise(t.payee))
}
