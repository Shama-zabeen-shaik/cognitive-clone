package com.cognitiveclone.phone.core.database.di

import android.content.Context
import androidx.room.Room
import com.cognitiveclone.phone.core.database.CheckInRecordDao
import com.cognitiveclone.phone.core.database.CognitiveCloneDatabase
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import com.cognitiveclone.phone.core.database.QueuedEventDao
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {

    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): CognitiveCloneDatabase =
        Room.databaseBuilder(context, CognitiveCloneDatabase::class.java, CognitiveCloneDatabase.DATABASE_NAME)
            // Pre-release app, no real user data to preserve yet -- destructive
            // migration is an acceptable simplification for now. Replace with a
            // real Migration before this ships with actual installs to upgrade.
            .fallbackToDestructiveMigration(dropAllTables = true)
            .build()

    @Provides
    fun provideQueuedEventDao(database: CognitiveCloneDatabase): QueuedEventDao = database.queuedEventDao()

    @Provides
    fun provideCheckInRecordDao(database: CognitiveCloneDatabase): CheckInRecordDao = database.checkInRecordDao()

    @Provides
    fun provideInterventionRecordDao(database: CognitiveCloneDatabase): InterventionRecordDao =
        database.interventionRecordDao()
}
