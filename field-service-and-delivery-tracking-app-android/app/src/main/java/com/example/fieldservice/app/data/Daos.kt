// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface JobDao {
    @Query("SELECT * FROM jobs WHERE assignedTo = :driver ORDER BY windowStart")
    fun observeForDriver(driver: String): Flow<List<JobEntity>>

    @Query("SELECT * FROM jobs WHERE id = :id")
    fun observe(id: String): Flow<JobEntity?>

    @Query("SELECT * FROM jobs")
    suspend fun all(): List<JobEntity>

    @Upsert
    suspend fun upsert(jobs: List<JobEntity>)
}

@Dao
interface OutboxDao {
    @Query("SELECT * FROM outbox ORDER BY seq")
    suspend fun all(): List<OutboxEntity>

    @Query("SELECT COUNT(*) FROM outbox")
    fun observeCount(): Flow<Int>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(item: OutboxEntity)

    @Query("DELETE FROM outbox")
    suspend fun clear()

    /** Replaces the queue in one transaction (after a sync renumbers base versions). */
    @Transaction
    suspend fun replaceAll(items: List<OutboxEntity>) {
        clear()
        items.forEach { insert(it) }
    }
}

@Dao
interface FixDao {
    @Insert
    suspend fun insert(fix: FixEntity)

    @Query("SELECT * FROM fixes WHERE time >= :from ORDER BY time")
    suspend fun since(from: Long): List<FixEntity>

    @Query("SELECT * FROM fixes WHERE time >= :from ORDER BY time")
    fun observeSince(from: Long): Flow<List<FixEntity>>

    @Query("UPDATE fixes SET uploaded = 1 WHERE time <= :upTo")
    suspend fun markUploaded(upTo: Long)

    @Query("DELETE FROM fixes WHERE uploaded = 1 AND time < :before")
    suspend fun purgeUploaded(before: Long)
}
