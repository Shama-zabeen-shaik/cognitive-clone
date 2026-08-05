package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

/** Result of classifying a raw coordinate against the user's [ConfiguredPlace]s. */
data class PlaceMatch(val place: SemanticPlace, val confidencePercent: Int)

/**
 * Module 6 pure classification logic: the nearest [ConfiguredPlace] whose
 * radius contains the point, else [SemanticPlaceType.UNKNOWN]. Runs
 * entirely on-device with no network calls -- this locality is what lets
 * raw coordinates stay off the wire (see
 * [com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot.rawCoordinates]).
 */
object SemanticPlaceClassifier {

    private const val EARTH_RADIUS_METERS = 6_371_000.0
    private const val UNKNOWN_LABEL = "Unknown"

    /** Confidence scales linearly from 100% at a place's center down to this value at the edge of its radius. */
    private const val MIN_CONFIDENCE_PERCENT = 60
    private const val MAX_CONFIDENCE_PERCENT = 100

    fun classify(latitude: Double, longitude: Double, configuredPlaces: List<ConfiguredPlace>): PlaceMatch {
        val nearestWithinRadius = configuredPlaces
            .map { configuredPlace -> configuredPlace to distanceMeters(latitude, longitude, configuredPlace.latitude, configuredPlace.longitude) }
            .filter { (configuredPlace, distance) -> distance <= configuredPlace.radiusMeters }
            .minByOrNull { (_, distance) -> distance }
            ?: return PlaceMatch(SemanticPlace(SemanticPlaceType.UNKNOWN, UNKNOWN_LABEL), confidencePercent = 0)

        val (configuredPlace, distance) = nearestWithinRadius
        val proximityRatio = (distance / configuredPlace.radiusMeters).coerceIn(0.0, 1.0)
        val confidence = (MAX_CONFIDENCE_PERCENT - proximityRatio * (MAX_CONFIDENCE_PERCENT - MIN_CONFIDENCE_PERCENT)).roundToInt()
        return PlaceMatch(configuredPlace.place, confidence)
    }

    private fun distanceMeters(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val dLat = Math.toRadians(lat2 - lat1)
        val dLon = Math.toRadians(lon2 - lon1)
        val a = sin(dLat / 2).pow(2) +
            cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) * sin(dLon / 2).pow(2)
        val c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return EARTH_RADIUS_METERS * c
    }
}
