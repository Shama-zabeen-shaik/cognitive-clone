package com.cognitiveclone.phone.core.sensing.environment.location

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import dagger.hilt.android.qualifiers.ApplicationContext
import java.net.URLDecoder
import java.net.URLEncoder
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

/**
 * Module 6 local config: one user-defined semantic place is a
 * [SemanticPlace] label/type plus the raw geofence
 * ([latitude]/[longitude]/[radiusMeters]) used to classify a live
 * location against it. This raw geofence config is local storage only and
 * is never sent upstream -- only the classified place that results from
 * matching against it (see [SemanticPlaceClassifier]) ever leaves the
 * device.
 */
data class ConfiguredPlace(
    val place: SemanticPlace,
    val latitude: Double,
    val longitude: Double,
    val radiusMeters: Float,
)

private val Context.semanticPlaceConfigDataStore: DataStore<Preferences> by preferencesDataStore(
    name = "semantic_place_config",
)

/**
 * Persists the user's [ConfiguredPlace] list via Jetpack DataStore
 * (Preferences). Places are manually encoded as one line per place --
 * fields separated by [FIELD_SEPARATOR], lines separated by
 * [LINE_SEPARATOR] -- with every field percent-encoded so a free-text
 * label containing a separator character can't corrupt the format. This
 * is a handful of small local records, so a hand-rolled encoding avoids
 * pulling in a JSON/serialization dependency for it.
 */
@Singleton
class SemanticPlaceConfigStore @Inject constructor(
    @ApplicationContext private val context: Context,
) {
    val configuredPlaces: Flow<List<ConfiguredPlace>> =
        context.semanticPlaceConfigDataStore.data.map { prefs -> decode(prefs[PLACES_KEY].orEmpty()) }

    suspend fun setConfiguredPlaces(places: List<ConfiguredPlace>) {
        context.semanticPlaceConfigDataStore.edit { prefs -> prefs[PLACES_KEY] = encode(places) }
    }

    private fun encode(places: List<ConfiguredPlace>): String =
        places.joinToString(separator = LINE_SEPARATOR) { configuredPlace ->
            listOf(
                configuredPlace.place.type.name,
                configuredPlace.place.label,
                configuredPlace.latitude.toString(),
                configuredPlace.longitude.toString(),
                configuredPlace.radiusMeters.toString(),
            ).joinToString(FIELD_SEPARATOR) { field -> URLEncoder.encode(field, "UTF-8") }
        }

    private fun decode(encoded: String): List<ConfiguredPlace> {
        if (encoded.isEmpty()) return emptyList()
        return encoded.split(LINE_SEPARATOR).mapNotNull { line -> decodeLine(line) }
    }

    private fun decodeLine(line: String): ConfiguredPlace? {
        val fields = line.split(FIELD_SEPARATOR).map { field -> URLDecoder.decode(field, "UTF-8") }
        if (fields.size != FIELD_COUNT) return null
        val (typeField, label, latField, lngField, radiusField) = fields
        val latitude = latField.toDoubleOrNull() ?: return null
        val longitude = lngField.toDoubleOrNull() ?: return null
        val radiusMeters = radiusField.toFloatOrNull() ?: return null
        val type = runCatching { SemanticPlaceType.valueOf(typeField) }.getOrDefault(SemanticPlaceType.OTHER)
        return ConfiguredPlace(SemanticPlace(type, label), latitude, longitude, radiusMeters)
    }

    private companion object {
        val PLACES_KEY = stringPreferencesKey("configured_places")
        const val FIELD_SEPARATOR = "|"
        const val LINE_SEPARATOR = "\n"
        const val FIELD_COUNT = 5
    }
}
