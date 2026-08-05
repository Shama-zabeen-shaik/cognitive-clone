package com.cognitiveclone.phone.core.sensing.behavior.interaction

/**
 * A single raw screen/unlock event. These are the module's most granular
 * signal and are never exposed outside it by default -- see
 * `RealScreenInteractionProvider`'s `debugRawEventsEnabled` flag, which
 * must be explicitly turned on before individual events are surfaced at
 * all (for a future diagnostics screen). Everything else in this module
 * only ever sees the aggregated [com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary].
 */
sealed class ScreenEvent(val atEpochMs: Long) {
    class ScreenOn(atEpochMs: Long) : ScreenEvent(atEpochMs)
    class ScreenOff(atEpochMs: Long) : ScreenEvent(atEpochMs)
    class UserPresent(atEpochMs: Long) : ScreenEvent(atEpochMs)
}
