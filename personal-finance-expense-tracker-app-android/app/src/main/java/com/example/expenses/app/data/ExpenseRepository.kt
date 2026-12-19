// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.data

import androidx.room.withTransaction
import com.example.expenses.core.budget.Budget
import com.example.expenses.core.categorize.Categorizer
import com.example.expenses.core.categorize.Suggestion
import com.example.expenses.core.io.Csv
import com.example.expenses.core.io.ImportResult
import com.example.expenses.core.io.StatementImporter
import com.example.expenses.core.model.Kind
import com.example.expenses.core.model.Transaction
import com.example.expenses.core.recurring.RecurringRule
import com.example.expenses.core.recurring.Schedules
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import java.time.LocalDate
import java.util.UUID

/** Everything the screens read and write. The rules themselves live in core. */
class ExpenseRepository(private val db: AppDatabase) {

    fun transactions(): Flow<List<Transaction>> = db.transactions().observeAll().map { l -> l.map { it.toModel() } }

    fun budgets(): Flow<List<Budget>> = db.budgets().observeAll().map { l -> l.map { it.toModel() } }

    fun recurringRules(): Flow<List<RecurringRule>> = db.recurring().observeAll().map { l -> l.map { it.toModel() } }

    private suspend fun categorizer(): Categorizer = Categorizer().apply {
        // learned entries are stored normalised; learn() normalises again, which is a no-op
        db.learned().all().forEach { learn(it.normalisedPayee, it.categoryId) }
    }

    suspend fun suggest(payee: String, kind: Kind): Suggestion = categorizer().suggest(payee, kind = kind)

    /** Saves an entry and remembers the category chosen for its payee. */
    suspend fun save(t: Transaction) = db.withTransaction {
        db.transactions().upsert(listOf(TransactionEntity.from(t)))
        val key = Categorizer.normalise(t.payee)
        if (key.isNotEmpty()) db.learned().upsert(LearnedPayeeEntity(key, t.categoryId))
    }

    suspend fun delete(id: String) = db.withTransaction {
        val t = db.transactions().get(id) ?: return@withTransaction
        db.transactions().delete(id)
        // a deleted rent/salary occurrence must not be regenerated tomorrow
        if (t.recurringId != null) db.recurring().skip(SkippedOccurrenceEntity(id))
    }

    suspend fun saveBudget(b: Budget) = db.budgets().upsert(BudgetEntity.from(b))

    suspend fun saveRule(r: RecurringRule) = db.recurring().upsert(RecurringRuleEntity.from(r))

    /** Creates recurring entries due up to [today]; safe to run any number of times. */
    suspend fun generateRecurring(today: LocalDate = LocalDate.now()): Int = db.withTransaction {
        val due = Schedules.due(
            db.recurring().all().map { it.toModel() },
            db.transactions().all().map { it.toModel() },
            today,
            db.recurring().skipped().toSet(),
        )
        db.transactions().upsert(due.map(TransactionEntity::from))
        due.size
    }

    suspend fun exportCsv(): String = Csv.export(db.transactions().all().map { it.toModel() })

    /** Parses a bank statement; nothing is saved until [commitImport]. */
    suspend fun previewImport(csv: String): ImportResult =
        StatementImporter(categorizer()).import(csv, db.transactions().all().map { it.toModel() },
            idPrefix = "imp-" + UUID.randomUUID().toString().take(8))

    suspend fun commitImport(result: ImportResult) =
        db.transactions().upsert(result.transactions.map(TransactionEntity::from))

    fun newId(): String = UUID.randomUUID().toString()
}
