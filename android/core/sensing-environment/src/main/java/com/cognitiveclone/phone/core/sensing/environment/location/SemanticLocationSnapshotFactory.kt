package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot

/**
 * Builds the outward-facing [SemanticLocationSnapshot] from a classified
 * [PlaceMatch]. [rawCoordinates] is populated only when
 * [developmentDiagnosticsEnabled] is true -- see that field's own KDoc on
 * [SemanticLocationSnapshot] for why: it exists solely for an on-device
 * diagnostics screen and must never be forwarded over the wire, which is
 * enforced separately in the event-sending layer -- this factory just
 * avoids populating it by default so it can't be misused accidentally.
 *
 * Internal (not exposed on [SemanticLocationProvider]) but visible to this
 * module's tests, so the diagnostics-flag behavior can be verified without
 * standing up a real `FusedLocationProviderClient`.
 */
internal fun buildSemanticLocationSnapshot(
    latitude: Double,
    longitude: Double,
    placeMatch: PlaceMatch,
    timestampEpochMs: Long,
    developmentDiagnosticsEnabled: Boolean,
): SemanticLocationSnapshot = SemanticLocationSnapshot(
    place = placeMatch.place,
    confidencePercent = placeMatch.confidencePercent,
    timestampEpochMs = timestampEpochMs,
    rawCoordinates = if (developmentDiagnosticsEnabled) latitude to longitude else null,
)
