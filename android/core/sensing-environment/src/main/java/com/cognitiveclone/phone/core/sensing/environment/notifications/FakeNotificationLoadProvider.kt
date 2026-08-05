package com.cognitiveclone.phone.core.sensing.environment.notifications

import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Scriptable, deterministic double for tests/demos -- never touches real notification APIs. */
class FakeNotificationLoadProvider(
    initial: NotificationLoadSummary = NotificationEventAggregator.emptySummary(nowEpochMs = 0L),
) : NotificationLoadProvider {

    private val _summary = MutableStateFlow(initial)
    override val summary: Flow<NotificationLoadSummary> = _summary.asStateFlow()

    fun emit(summary: NotificationLoadSummary) {
        _summary.value = summary
    }
}
