package com.cognitiveclone.phone.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.first
import javax.inject.Inject
import javax.inject.Singleton

private val Context.sequenceDataStore by preferencesDataStore(name = "event_sequence_number")

/**
 * Reliable-delivery: a monotonically increasing per-device sequence number
 * for `event` frames. Starts at 1, persisted via DataStore so it survives
 * process death, and never resets while the app is installed (per spec,
 * "only offline-replay may resend an old one" — that's a queue-replay
 * concern, not a reason to rewind this counter).
 */
@Singleton
class SequenceNumberProvider @Inject constructor(@ApplicationContext private val context: Context) {

    private object Keys {
        val SEQUENCE_NUMBER = longPreferencesKey("sequence_number")
    }

    /** Atomically increments and persists the counter, returning the new value (first call returns 1). */
    suspend fun next(): Long {
        var result = 0L
        context.sequenceDataStore.edit { prefs ->
            val current = prefs[Keys.SEQUENCE_NUMBER] ?: 0L
            result = current + 1
            prefs[Keys.SEQUENCE_NUMBER] = result
        }
        return result
    }

    suspend fun current(): Long = context.sequenceDataStore.data.first()[Keys.SEQUENCE_NUMBER] ?: 0L
}
