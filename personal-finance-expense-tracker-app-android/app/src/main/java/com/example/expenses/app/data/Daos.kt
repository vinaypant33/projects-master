// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.data

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow
import java.time.LocalDate

@Dao
interface TransactionDao {
    @Query("SELECT * FROM transactions ORDER BY date DESC, id DESC")
    fun observeAll(): Flow<List<TransactionEntity>>

    @Query("SELECT * FROM transactions WHERE date BETWEEN :from AND :to ORDER BY date DESC, id DESC")
    fun observeBetween(from: LocalDate, to: LocalDate): Flow<List<TransactionEntity>>

    @Query("SELECT * FROM transactions")
    suspend fun all(): List<TransactionEntity>

    @Query("SELECT * FROM transactions WHERE id = :id")
    suspend fun get(id: String): TransactionEntity?

    @Upsert
    suspend fun upsert(items: List<TransactionEntity>)

    @Query("DELETE FROM transactions WHERE id = :id")
    suspend fun delete(id: String)
}

@Dao
interface BudgetDao {
    @Query("SELECT * FROM budgets ORDER BY categoryId")
    fun observeAll(): Flow<List<BudgetEntity>>

    @Upsert
    suspend fun upsert(b: BudgetEntity)

    @Delete
    suspend fun delete(b: BudgetEntity)
}

@Dao
interface RecurringDao {
    @Query("SELECT * FROM recurring_rules")
    suspend fun all(): List<RecurringRuleEntity>

    @Query("SELECT * FROM recurring_rules ORDER BY payee")
    fun observeAll(): Flow<List<RecurringRuleEntity>>

    @Upsert
    suspend fun upsert(r: RecurringRuleEntity)

    @Query("SELECT transactionId FROM skipped_occurrences")
    suspend fun skipped(): List<String>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun skip(s: SkippedOccurrenceEntity)
}

@Dao
interface LearnedPayeeDao {
    @Query("SELECT * FROM learned_payees")
    suspend fun all(): List<LearnedPayeeEntity>

    @Upsert
    suspend fun upsert(p: LearnedPayeeEntity)
}
