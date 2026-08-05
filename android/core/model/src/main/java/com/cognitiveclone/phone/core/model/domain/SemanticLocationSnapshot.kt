package com.cognitiveclone.phone.core.model.domain

/** Module 6 — user-configured semantic place kinds (labels are user-editable free text, this is just the bucket). */
enum class SemanticPlaceType {
    HOME,
    OFFICE,
    GYM,
    COMMUTE,
    OTHER,
    UNKNOWN,
}

/** One user-configured semantic place (Settings screen), classified against locally. */
data class SemanticPlace(
    val type: SemanticPlaceType,
    val label: String,
)

/**
 * Module 6 — optional. Only produced when the user has granted location
 * access (`CapabilityNames.LOCATION`); the app remains fully useful
 * without it. Classification happens locally: only [place] is ever sent
 * upstream by default. [rawCoordinates] is populated only when the
 * development diagnostics setting is on, and is never sent over the wire
 * even then -- it exists solely for the on-device Diagnostics screen.
 */
data class SemanticLocationSnapshot(
    val place: SemanticPlace,
    val confidencePercent: Int,
    val timestampEpochMs: Long,
    val rawCoordinates: Pair<Double, Double>? = null,
)
