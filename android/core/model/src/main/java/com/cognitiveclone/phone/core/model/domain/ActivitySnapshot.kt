package com.cognitiveclone.phone.core.model.domain

/** Module 2 — mirrors the Activity Recognition Transition API's activity types. */
enum class ActivityType {
    STILL,
    WALKING,
    RUNNING,
    CYCLING,
    IN_VEHICLE,
    UNKNOWN,
}

/** The device's current activity as of the last transition callback. */
data class ActivitySnapshot(
    val activityType: ActivityType,
    val confidencePercent: Int,
    val startedAtEpochMs: Long,
    val currentDurationMs: Long,
)

/**
 * Rolling-window mobility summary (Module 2) built from a sequence of
 * [ActivitySnapshot] transitions plus step-counter deltas. Emitted by
 * `core.sensing.*` activity providers (real: Activity Recognition
 * Transition API; fake: a scripted/synthetic sequence for tests and demo
 * mode) on a fixed cadence, independent of how often transitions fire.
 */
data class MobilitySummary(
    val windowStartEpochMs: Long,
    val windowEndEpochMs: Long,
    val current: ActivitySnapshot,
    val stepCountDelta: Int,
    val stationaryDurationMs: Long,
    val movementDurationMs: Long,
)
