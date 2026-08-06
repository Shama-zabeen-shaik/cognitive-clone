package com.cognitiveclone.phone.feature.intervention

/** Consent-first local policy shared by the phone intervention surfaces. */
enum class BuddyMode { SUPPORT_AVAILABLE, GUIDED_BREATHING_READY, BREATHING_TOGETHER, QUIET_SUPPORT_ACTIVE, AMBIENT_SUPPORT_ACTIVE, RECOVERY_COMPLETE, MEETING_SAFE }

data class CognitiveBuddyPreferences(
    val audioAllowed: Boolean = false,
    val meetingSafeMode: Boolean = true,
    val defaultAudioInMeetings: Boolean = false,
    val ambientSupportAllowed: Boolean = true,
    val showBuddyVisual: Boolean = true,
)

data class CognitiveBuddyPresentation(
    val mode: BuddyMode,
    val message: String,
    val audioEnabled: Boolean,
    val requiresAcceptance: Boolean,
)

fun buddyPresentation(
    mode: BuddyMode,
    preferences: CognitiveBuddyPreferences = CognitiveBuddyPreferences(),
): CognitiveBuddyPresentation {
    val canUseAudio = preferences.audioAllowed && (!preferences.meetingSafeMode || preferences.defaultAudioInMeetings)
    return when (mode) {
        BuddyMode.GUIDED_BREATHING_READY -> CognitiveBuddyPresentation(mode, "I'm here. Want to take one breath together?", false, true)
        BuddyMode.BREATHING_TOGETHER -> CognitiveBuddyPresentation(mode, "I'm with you. Slowly breathe in.", canUseAudio, false)
        BuddyMode.QUIET_SUPPORT_ACTIVE -> CognitiveBuddyPresentation(mode, "Quiet support is available.", false, false)
        BuddyMode.AMBIENT_SUPPORT_ACTIVE -> CognitiveBuddyPresentation(mode, "Quiet support is active.", false, false)
        BuddyMode.RECOVERY_COMPLETE -> CognitiveBuddyPresentation(mode, "Good reset. I'll stay quiet unless you need me.", false, false)
        BuddyMode.MEETING_SAFE -> CognitiveBuddyPresentation(mode, "Meeting-safe mode is active.", false, true)
        BuddyMode.SUPPORT_AVAILABLE -> CognitiveBuddyPresentation(mode, "A short reset may help.", false, true)
    }
}
