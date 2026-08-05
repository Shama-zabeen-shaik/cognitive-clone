package com.cognitiveclone.phone.feature.intervention

/**
 * Pure phase-timing state machine for the guided breathing screen (Module
 * 9). Deliberately free of Compose/coroutines/wall-clock reads: given a
 * total elapsed duration since the exercise started, [snapshotAt] returns
 * where the exercise is now. This makes the entire inhale/hold/exhale/
 * repeat/complete logic unit-testable without any Compose UI testing
 * infrastructure (which isn't set up in this project) -- see
 * `BreathingCycleStateTest`. The caller (`BreathingViewModel`) owns driving
 * elapsed time (a coroutine tick loop against `System.currentTimeMillis()`)
 * and just feeds it in.
 *
 * Default phase timings -- Inhale 4s, Hold 4s, Exhale 4s -- are a common,
 * easy-to-follow box-breathing-adjacent cadence (no hold-after-exhale,
 * since this is meant as a quick in-app nudge rather than a full guided
 * meditation session). Not spec-mandated; there is no physical device to
 * validate the feel of this against, so treat these as a reasonable
 * starting point to tune later, not a measured-correct value.
 *
 * [cyclesToComplete] defaults to 3 (~12s total) for the same reason --
 * long enough to be a real pause, short enough not to ask too much of an
 * already-overloaded user.
 */
class BreathingCycleState(
    private val phaseDurationsMs: Map<Phase, Long> = DEFAULT_PHASE_DURATIONS_MS,
    private val cyclesToComplete: Int = DEFAULT_CYCLES_TO_COMPLETE,
) {
    enum class Phase { INHALE, HOLD, EXHALE }

    /**
     * @property phaseFraction 0f (phase just started) to 1f (phase just ended), for driving the growing/holding/shrinking circle animation.
     * @property completedCycles Full inhale-hold-exhale cycles finished so far (0-indexed while in progress).
     * @property isFinished True once [cyclesToComplete] full cycles have elapsed; the caller should stop ticking and show completion feedback.
     */
    data class Snapshot(
        val phase: Phase,
        val phaseElapsedMs: Long,
        val phaseRemainingMs: Long,
        val phaseFraction: Float,
        val completedCycles: Int,
        val isFinished: Boolean,
    )

    private val phaseOrder = listOf(Phase.INHALE, Phase.HOLD, Phase.EXHALE)
    private val cycleDurationMs = phaseOrder.sumOf { phaseDurationsMs.getValue(it) }
    private val totalDurationMs = cycleDurationMs * cyclesToComplete

    fun snapshotAt(totalElapsedMs: Long): Snapshot {
        if (totalElapsedMs >= totalDurationMs) {
            return Snapshot(
                phase = Phase.EXHALE,
                phaseElapsedMs = phaseDurationsMs.getValue(Phase.EXHALE),
                phaseRemainingMs = 0L,
                phaseFraction = 1f,
                completedCycles = cyclesToComplete,
                isFinished = true,
            )
        }

        val clampedElapsedMs = totalElapsedMs.coerceAtLeast(0L)
        val completedCycles = (clampedElapsedMs / cycleDurationMs).toInt()
        var withinCycleMs = clampedElapsedMs % cycleDurationMs

        for (phase in phaseOrder) {
            val duration = phaseDurationsMs.getValue(phase)
            if (withinCycleMs < duration) {
                return Snapshot(
                    phase = phase,
                    phaseElapsedMs = withinCycleMs,
                    phaseRemainingMs = duration - withinCycleMs,
                    phaseFraction = if (duration > 0L) withinCycleMs.toFloat() / duration.toFloat() else 1f,
                    completedCycles = completedCycles,
                    isFinished = false,
                )
            }
            withinCycleMs -= duration
        }

        // Unreachable given the modulo above (withinCycleMs < cycleDurationMs
        // always lands inside one of the three phases), but fail safe rather
        // than throw if a future phase-duration change makes it reachable.
        val exhaleDuration = phaseDurationsMs.getValue(Phase.EXHALE)
        return Snapshot(Phase.EXHALE, exhaleDuration, 0L, 1f, completedCycles, false)
    }

    companion object {
        const val DEFAULT_CYCLES_TO_COMPLETE = 3
        val DEFAULT_PHASE_DURATIONS_MS: Map<Phase, Long> = mapOf(
            Phase.INHALE to 4_000L,
            Phase.HOLD to 4_000L,
            Phase.EXHALE to 4_000L,
        )
    }
}
