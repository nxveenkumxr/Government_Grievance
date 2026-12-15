package com.civicresolve.app.data.local

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase

@Entity(tableName = "complaint_drafts")
data class ComplaintDraftEntity(
    @PrimaryKey(autoGenerate = true) val localId: Long = 0,
    val clientUuid: String,
    val departmentId: Int,
    val departmentName: String,
    val categoryId: Int?,
    val subcategoryId: Int?,
    val title: String,
    val location: String,
    val district: String,
    val taluk: String,
    val villageTown: String,
    val latitude: Double?,
    val longitude: Double?,
    val contactPhone: String,
    val description: String,
    val priority: String,
    val attachmentUri: String?,
    val syncStatus: String = "DRAFT", // DRAFT | QUEUED | SYNCED | ERROR
    val errorMessage: String = "",
    val createdAt: Long = System.currentTimeMillis()
)

@Entity(tableName = "cached_payloads")
data class CachedPayloadEntity(
    @PrimaryKey val cacheKey: String,
    val jsonBody: String,
    val updatedAt: Long = System.currentTimeMillis()
)

@Dao
interface ComplaintDraftDao {
    @Query("SELECT * FROM complaint_drafts ORDER BY createdAt DESC")
    suspend fun getAll(): List<ComplaintDraftEntity>

    @Query("SELECT * FROM complaint_drafts WHERE syncStatus = 'QUEUED' ORDER BY createdAt ASC")
    suspend fun getQueued(): List<ComplaintDraftEntity>

    @Query("SELECT COUNT(*) FROM complaint_drafts WHERE syncStatus IN ('DRAFT', 'QUEUED', 'ERROR')")
    suspend fun countPending(): Int

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(draft: ComplaintDraftEntity): Long

    @Query("UPDATE complaint_drafts SET syncStatus = :status, errorMessage = :err WHERE localId = :id")
    suspend fun updateSyncState(id: Long, status: String, err: String = "")

    @Query("DELETE FROM complaint_drafts WHERE localId = :id")
    suspend fun deleteById(id: Long)
}

@Dao
interface CachedPayloadDao {
    @Query("SELECT * FROM cached_payloads WHERE cacheKey = :key LIMIT 1")
    suspend fun get(key: String): CachedPayloadEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun put(entry: CachedPayloadEntity)
}

@Database(entities = [ComplaintDraftEntity::class, CachedPayloadEntity::class], version = 1, exportSchema = false)
abstract class CivicDatabase : RoomDatabase() {
    abstract fun draftDao(): ComplaintDraftDao
    abstract fun cacheDao(): CachedPayloadDao

    companion object {
        @Volatile
        private var INSTANCE: CivicDatabase? = null

        fun getInstance(context: Context): CivicDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    CivicDatabase::class.java,
                    "civicconnect_offline.db"
                ).build().also { INSTANCE = it }
            }
        }
    }
}
