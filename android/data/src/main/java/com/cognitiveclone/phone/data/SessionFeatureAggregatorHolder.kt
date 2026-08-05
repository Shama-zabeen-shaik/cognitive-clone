package com.cognitiveclone.phone.data

import com.cognitiveclone.phone.core.features.CognitiveFeatureAggregator
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Owns the single live [CognitiveFeatureAggregator] instance for as long as
 * a connected session is meant to be active. Deliberately survives a
 * transient disconnect/reconnect ([ConnectionRepository]'s automatic retry
 * loop) so the "current session" rolling window isn't reset by a brief
 * network blip -- only an explicit [ConnectionRepository.disconnect] ends
 * it. `core/sensing-*` providers and `domain` use cases feed it via
 * [current]; nothing here subscribes to any provider itself.
 */
@Singleton
class SessionFeatureAggregatorHolder @Inject constructor() {

    @Volatile
    private var aggregator: CognitiveFeatureAggregator? = null

    /** No-op if a session is already active -- see class doc comment on why reconnects don't restart it. */
    fun startSessionIfNeeded(nowEpochMs: Long) {
        if (aggregator == null) {
            aggregator = CognitiveFeatureAggregator(nowEpochMs)
        }
    }

    fun endSession() {
        aggregator = null
    }

    fun current(): CognitiveFeatureAggregator? = aggregator
}
