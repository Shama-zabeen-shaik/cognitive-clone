package com.cognitiveclone.phone.feature.intervention

import android.content.Context
import android.os.VibrationEffect
import android.os.Vibrator

/** Distinct, intentionally gentle cues for the guided breathing phases. */
internal enum class BreathingHapticCue {
    INHALE,
    HOLD,
    EXHALE,
    COMPLETE,
}

internal fun hapticCueFor(snapshot: BreathingCycleState.Snapshot): BreathingHapticCue = when {
    snapshot.isFinished -> BreathingHapticCue.COMPLETE
    snapshot.phase == BreathingCycleState.Phase.INHALE -> BreathingHapticCue.INHALE
    snapshot.phase == BreathingCycleState.Phase.HOLD -> BreathingHapticCue.HOLD
    else -> BreathingHapticCue.EXHALE
}

/**
 * Plays low-intensity, phase-specific vibration effects. This uses only the
 * normal VIBRATE permission and performs no background or continuous
 * vibration. The longest individual pulse is 110 ms.
 */
internal class BreathingHapticPlayer(context: Context) {
    private val vibrator = context.applicationContext.getSystemService(Vibrator::class.java)

    fun play(cue: BreathingHapticCue) {
        if (vibrator?.hasVibrator() != true) return
        vibrator.vibrate(effectFor(cue))
    }

    private fun effectFor(cue: BreathingHapticCue): VibrationEffect = when (cue) {
        BreathingHapticCue.INHALE -> VibrationEffect.createOneShot(70L, 72)
        BreathingHapticCue.HOLD -> VibrationEffect.createOneShot(35L, 48)
        BreathingHapticCue.EXHALE -> VibrationEffect.createOneShot(110L, 58)
        BreathingHapticCue.COMPLETE -> VibrationEffect.createWaveform(
            longArrayOf(0L, 55L, 90L, 80L),
            intArrayOf(0, 72, 0, 92),
            -1,
        )
    }
}
