package com.cognitiveclone.phone.feature.intervention

import org.junit.Assert.assertEquals
import org.junit.Test

class BreathingHapticsTest {

    private val cycle = BreathingCycleState(cyclesToComplete = 1)

    @Test
    fun `each breathing phase maps to a distinct haptic cue`() {
        assertEquals(BreathingHapticCue.INHALE, hapticCueFor(cycle.snapshotAt(0L)))
        assertEquals(BreathingHapticCue.HOLD, hapticCueFor(cycle.snapshotAt(4_000L)))
        assertEquals(BreathingHapticCue.EXHALE, hapticCueFor(cycle.snapshotAt(8_000L)))
    }

    @Test
    fun `finished exercise maps to completion cue`() {
        assertEquals(BreathingHapticCue.COMPLETE, hapticCueFor(cycle.snapshotAt(12_000L)))
    }
}
