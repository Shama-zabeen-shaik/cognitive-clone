package com.cognitiveclone.phone.feature.context

import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType

/**
 * Pure formatting/decision helpers for the Live Context screen (Module 14),
 * kept free of any Compose/Android dependency so they can be unit tested
 * directly without Compose UI testing infrastructure (see
 * `LiveContextFormattingTest`).
 */
object LiveContextFormatting {

    /**
     * [FeatureWindowScores][com.cognitiveclone.phone.core.model.domain.FeatureWindowScores]
     * marks several scores nullable specifically to mean "not enough data
     * yet" (e.g. no completed intervention/check-in in the window) -- this
     * must never be displayed as a bare 0%, which would misrepresent an
     * absent signal as a measured low score.
     */
    fun formatScore(score: Double?): String =
        if (score == null) "Not enough data yet" else "${(score * 100).toInt()}%"

    /**
     * This project's convention (see
     * [CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE][com.cognitiveclone.phone.core.model.domain.CapabilityState])
     * is to never claim "Live" data when there has been no way to verify it
     * end-to-end on a physical device. There is no physical phone available
     * for this build, so this only ever returns "Live" once a session's
     * feature aggregator is actually running AND the socket is CONNECTED --
     * both must hold, since either alone (a stale aggregator from a dropped
     * session, or a connection with no aggregator yet started) still means
     * the numbers on screen aren't a trustworthy live read.
     */
    fun dataSourceLabel(aggregatorActive: Boolean, connectionStatus: ConnectionStatus): String =
        if (aggregatorActive && connectionStatus == ConnectionStatus.CONNECTED) {
            "Live"
        } else {
            "Not yet validated on physical device"
        }

    /** [SemanticLocationProvider][com.cognitiveclone.phone.core.sensing.environment.location.SemanticLocationProvider] is optional -- degrade gracefully rather than showing a blank/UNKNOWN label. */
    fun placeDisplayLabel(type: SemanticPlaceType, label: String): String =
        if (type == SemanticPlaceType.UNKNOWN) {
            "Not configured"
        } else if (label.isNotBlank()) {
            label
        } else {
            type.name.lowercase().replaceFirstChar { it.uppercase() }
        }

    /** [DeviceContextProvider][com.cognitiveclone.phone.core.sensing.environment.devicecontext.DeviceContextProvider]'s Real implementation reports -1 when the battery read fails -- never show that as "-1%". */
    fun formatBatteryPercent(percent: Int): String =
        if (percent < 0) "Unknown" else "$percent%"
}
