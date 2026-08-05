package com.cognitiveclone.phone.feature.onboarding

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

private const val CONSENT_DATASTORE_NAME = "onboarding_consent"

/**
 * `internal` (not `private`) so tests in this module can reset it between
 * runs via `edit { it.clear() }` -- the `preferencesDataStore` delegate
 * caches its `DataStore` instance for the lifetime of the classloader, so
 * merely deleting the backing file between test methods does not reset
 * already-in-memory state.
 */
internal val Context.consentDataStore by preferencesDataStore(name = CONSENT_DATASTORE_NAME)

/** The fixed set of per-signal consent toggles shown on the onboarding screen (Module 14). */
object ConsentSignals {
    const val ACTIVITY = "activity"
    const val SCREEN_INTERACTION = "screen_interaction"
    const val APP_USAGE = "app_usage"
    const val NOTIFICATIONS = "notifications"
    const val SEMANTIC_LOCATION = "semantic_location"
    const val DEVICE_CONTEXT = "device_context"

    val ALL: List<String> = listOf(
        ACTIVITY,
        SCREEN_INTERACTION,
        APP_USAGE,
        NOTIFICATIONS,
        SEMANTIC_LOCATION,
        DEVICE_CONTEXT,
    )

    /** Human-readable label for a signal, for the consent toggle list. */
    fun labelFor(signalName: String): String = when (signalName) {
        ACTIVITY -> "Activity"
        SCREEN_INTERACTION -> "Screen Interaction"
        APP_USAGE -> "App Usage"
        NOTIFICATIONS -> "Notifications"
        SEMANTIC_LOCATION -> "Semantic Location"
        DEVICE_CONTEXT -> "Device Context"
        else -> signalName
    }

    /** Short explanation shown under each toggle. */
    fun descriptionFor(signalName: String): String = when (signalName) {
        ACTIVITY -> "Coarse activity/mobility state (e.g. walking, driving, still), never raw sensor streams."
        SCREEN_INTERACTION -> "Screen on/off and interaction-rhythm summaries, never what's on screen."
        APP_USAGE -> "App-usage-load summaries, never which specific apps or content."
        NOTIFICATIONS -> "Notification-load summaries (count/frequency), never title, body, or sender."
        SEMANTIC_LOCATION -> "Optional: semantic place category (e.g. \"home\", \"work\"), never raw GPS coordinates."
        DEVICE_CONTEXT -> "Battery, connectivity, and device-state summaries."
        else -> ""
    }

    /** All signals default to enabled except Semantic Location, which is explicitly optional per the project spec. */
    fun defaultFor(signalName: String): Boolean = signalName != SEMANTIC_LOCATION
}

/**
 * DataStore(Preferences)-backed store for the per-signal consent toggles shown
 * on the onboarding screen (Module 14). Follows the same pattern as
 * `core.network.ConnectionProfileStore`.
 *
 * **Known limitation (documented, not silently skipped):** these toggles are
 * persisted here but are *not yet wired* to actually gate the sensing
 * providers in `core/sensing-behavior` / `core/sensing-environment` from
 * collecting their respective signal when disabled. That wiring — reading
 * this store from each provider (or from a central gate they all consult) —
 * is a follow-up pass; this pass only makes the user's choice durable and
 * observable.
 */
@Singleton
class ConsentStore @Inject constructor(@ApplicationContext private val context: Context) {

    /** Current consent map, keyed by [ConsentSignals] constant, always containing all of [ConsentSignals.ALL]. */
    val consent: Flow<Map<String, Boolean>> = context.consentDataStore.data.map { prefs ->
        ConsentSignals.ALL.associateWith { name ->
            prefs[booleanPreferencesKey(name)] ?: ConsentSignals.defaultFor(name)
        }
    }

    suspend fun setEnabled(signalName: String, enabled: Boolean) {
        context.consentDataStore.edit { it[booleanPreferencesKey(signalName)] = enabled }
    }
}
