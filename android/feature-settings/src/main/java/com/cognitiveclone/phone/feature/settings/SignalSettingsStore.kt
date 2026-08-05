package com.cognitiveclone.phone.feature.settings

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

// internal (not private): the `preferencesDataStore` delegate is a
// process-wide singleton keyed by file path, not by Context instance -- once
// created it never re-reads from disk. Tests need direct access to clear it
// between methods (see SignalSettingsStoreTest), which Kotlin's test-source-set
// friend-paths make possible for `internal`.
internal val Context.signalSettingsDataStore by preferencesDataStore(name = "signal_settings")

/**
 * The six sensing signals this app collects, one per `core:sensing-behavior`/
 * `core:sensing-environment` provider: [ACTIVITY] and [APP_USAGE] and
 * [SCREEN_INTERACTION] (behavior), [NOTIFICATION_LOAD] and
 * [SEMANTIC_LOCATION] and [DEVICE_CONTEXT] (environment).
 */
object SignalNames {
    const val ACTIVITY = "activity"
    const val APP_USAGE = "app_usage"
    const val SCREEN_INTERACTION = "screen_interaction"
    const val NOTIFICATION_LOAD = "notification_load"
    const val SEMANTIC_LOCATION = "semantic_location"
    const val DEVICE_CONTEXT = "device_context"

    val ALL: List<String> = listOf(
        ACTIVITY,
        APP_USAGE,
        SCREEN_INTERACTION,
        NOTIFICATION_LOAD,
        SEMANTIC_LOCATION,
        DEVICE_CONTEXT,
    )
}

/**
 * DataStore-backed, per-signal enable/disable toggle set, plus a persisted
 * "sensing enabled" flag for the Settings screen's "Stop sensing" control.
 *
 * KNOWN SEAM: the eventual single source of truth for "is signal X allowed
 * to run" ideally belongs in one shared place (e.g. `feature-onboarding`'s
 * consent store, being built concurrently by a sibling agent as this file is
 * written). `feature-settings` cannot depend on a sibling feature module in
 * this project's architecture (feature modules only depend on `core:*`/
 * `data`/`domain`, never on each other), so this pass intentionally
 * duplicates a minimal local toggle set here rather than block on that
 * dependency existing yet. A later pass should either (a) move this into a
 * shared `core` module both `feature-settings` and `feature-onboarding`
 * depend on, or (b) have one own persistence and the other observe it
 * through `data`/`domain`. Until then, this store and onboarding's consent
 * store are two independent, non-synchronized toggle sets.
 */
@Singleton
class SignalSettingsStore @Inject constructor(@ApplicationContext private val context: Context) {

    private object Keys {
        val SENSING_ENABLED = booleanPreferencesKey("sensing_enabled")
        fun signalEnabled(name: String) = booleanPreferencesKey("signal_enabled_$name")
    }

    /** Whether sensing should be running at all, independent of individual signal toggles. Defaults to enabled. */
    val sensingEnabled: Flow<Boolean> = context.signalSettingsDataStore.data.map { prefs ->
        prefs[Keys.SENSING_ENABLED] ?: DEFAULT_SENSING_ENABLED
    }

    suspend fun setSensingEnabled(enabled: Boolean) {
        context.signalSettingsDataStore.edit { it[Keys.SENSING_ENABLED] = enabled }
    }

    /** [SignalNames.ALL] -> whether that signal is enabled. Unset signals default to enabled. */
    val signalStates: Flow<Map<String, Boolean>> = context.signalSettingsDataStore.data.map { prefs ->
        SignalNames.ALL.associateWith { name -> prefs[Keys.signalEnabled(name)] ?: DEFAULT_SIGNAL_ENABLED }
    }

    suspend fun setSignalEnabled(name: String, enabled: Boolean) {
        context.signalSettingsDataStore.edit { it[Keys.signalEnabled(name)] = enabled }
    }

    companion object {
        const val DEFAULT_SIGNAL_ENABLED = true
        const val DEFAULT_SENSING_ENABLED = true
    }
}
