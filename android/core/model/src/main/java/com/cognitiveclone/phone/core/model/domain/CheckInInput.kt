package com.cognitiveclone.phone.core.model.domain

/** Module 8's three check-in dimensions. */
enum class FocusLevel { HIGH, MEDIUM, LOW }
enum class EnergyLevel { HIGH, MEDIUM, LOW }
enum class OverloadLevel { CALM, MANAGEABLE, OVERWHELMED }

/**
 * One check-in submission. [note] is disabled by default (Module 8:
 * "Optional note -- disabled by default, stored locally unless explicitly
 * shared") -- the check-in UI must not populate it unless the user has
 * explicitly enabled notes in Settings, and even then it is stored locally
 * only: [com.cognitiveclone.phone.domain.SubmitCheckIn] never includes it
 * in the outgoing event payload.
 */
data class CheckInInput(
    val focus: FocusLevel,
    val energy: EnergyLevel,
    val overload: OverloadLevel,
    val note: String? = null,
)
