// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import com.example.expenses.core.model.Kind
import java.time.LocalDate

class Converters {
    /** ISO dates sort correctly as text, so date range queries work. */
    @TypeConverter fun dateToText(d: LocalDate?): String? = d?.toString()
    @TypeConverter fun textToDate(s: String?): LocalDate? = s?.let(LocalDate::parse)
    @TypeConverter fun kindToText(k: Kind): String = k.name
    @TypeConverter fun textToKind(s: String): Kind = Kind.valueOf(s)
}

@Database(
    entities = [TransactionEntity::class, BudgetEntity::class, RecurringRuleEntity::class,
        SkippedOccurrenceEntity::class, LearnedPayeeEntity::class],
    version = 1,
    exportSchema = true,
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun transactions(): TransactionDao
    abstract fun budgets(): BudgetDao
    abstract fun recurring(): RecurringDao
    abstract fun learned(): LearnedPayeeDao

    companion object {
        fun create(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "expenses.db").build()
    }
}
