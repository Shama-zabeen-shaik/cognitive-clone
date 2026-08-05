package com.cognitiveclone.phone.feature.intervention

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BreathingCycleStateTest {

    // 4s/4s/4s default phases, 3 cycles => 12s per cycle, 36s total.
    private val state = BreathingCycleState()

    @Test
    fun `starts in INHALE at zero elapsed`() {
        val snapshot = state.snapshotAt(0L)
        assertEquals(BreathingCycleState.Phase.INHALE, snapshot.phase)
        assertEquals(0L, snapshot.phaseElapsedMs)
        assertEquals(4_000L, snapshot.phaseRemainingMs)
        assertEquals(0f, snapshot.phaseFraction)
        assertEquals(0, snapshot.completedCycles)
        assertFalse(snapshot.isFinished)
    }

    @Test
    fun `midway through inhale reports the correct fraction`() {
        val snapshot = state.snapshotAt(2_000L)
        assertEquals(BreathingCycleState.Phase.INHALE, snapshot.phase)
        assertEquals(2_000L, snapshot.phaseElapsedMs)
        assertEquals(2_000L, snapshot.phaseRemainingMs)
        assertEquals(0.5f, snapshot.phaseFraction)
    }

    @Test
    fun `transitions to HOLD at the inhale boundary`() {
        val snapshot = state.snapshotAt(4_000L)
        assertEquals(BreathingCycleState.Phase.HOLD, snapshot.phase)
        assertEquals(0L, snapshot.phaseElapsedMs)
    }

    @Test
    fun `transitions to EXHALE at the hold boundary`() {
        val snapshot = state.snapshotAt(8_000L)
        assertEquals(BreathingCycleState.Phase.EXHALE, snapshot.phase)
        assertEquals(0L, snapshot.phaseElapsedMs)
    }

    @Test
    fun `completes one cycle and returns to INHALE at the cycle boundary`() {
        val snapshot = state.snapshotAt(12_000L)
        assertEquals(BreathingCycleState.Phase.INHALE, snapshot.phase)
        assertEquals(1, snapshot.completedCycles)
        assertFalse(snapshot.isFinished)
    }

    @Test
    fun `reports two completed cycles at the start of the third`() {
        val snapshot = state.snapshotAt(24_000L)
        assertEquals(BreathingCycleState.Phase.INHALE, snapshot.phase)
        assertEquals(2, snapshot.completedCycles)
        assertFalse(snapshot.isFinished)
    }

    @Test
    fun `is not finished one millisecond before the third cycle ends`() {
        val snapshot = state.snapshotAt(35_999L)
        assertFalse(snapshot.isFinished)
    }

    @Test
    fun `finishes exactly at the configured cycle count`() {
        val snapshot = state.snapshotAt(36_000L)
        assertTrue(snapshot.isFinished)
        assertEquals(3, snapshot.completedCycles)
        assertEquals(0L, snapshot.phaseRemainingMs)
    }

    @Test
    fun `stays finished for any elapsed time beyond completion`() {
        val snapshot = state.snapshotAt(1_000_000L)
        assertTrue(snapshot.isFinished)
    }

    @Test
    fun `respects custom phase durations and cycle count`() {
        val custom = BreathingCycleState(
            phaseDurationsMs = mapOf(
                BreathingCycleState.Phase.INHALE to 1_000L,
                BreathingCycleState.Phase.HOLD to 1_000L,
                BreathingCycleState.Phase.EXHALE to 1_000L,
            ),
            cyclesToComplete = 1,
        )

        assertFalse(custom.snapshotAt(2_999L).isFinished)
        assertTrue(custom.snapshotAt(3_000L).isFinished)
    }

    @Test
    fun `negative elapsed time is clamped to the start rather than throwing`() {
        val snapshot = state.snapshotAt(-500L)
        assertEquals(BreathingCycleState.Phase.INHALE, snapshot.phase)
        assertEquals(0L, snapshot.phaseElapsedMs)
    }
}
