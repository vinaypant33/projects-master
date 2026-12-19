// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType

class Converters {
    @TypeConverter fun statusToText(s: JobStatus?): String? = s?.name
    @TypeConverter fun textToStatus(s: String?): JobStatus? = s?.let(JobStatus::valueOf)
    @TypeConverter fun typeToText(t: JobType): String = t.name
    @TypeConverter fun textToType(s: String): JobType = JobType.valueOf(s)
}

@Database(entities = [JobEntity::class, OutboxEntity::class, FixEntity::class], version = 1, exportSchema = true)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun jobs(): JobDao
    abstract fun outbox(): OutboxDao
    abstract fun fixes(): FixDao

    companion object {
        fun create(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "fieldservice.db").build()
    }
}
