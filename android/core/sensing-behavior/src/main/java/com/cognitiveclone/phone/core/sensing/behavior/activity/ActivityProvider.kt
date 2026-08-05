package com.cognitiveclone.phone.core.sensing.behavior.activity

import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import kotlinx.coroutines.flow.Flow

/**
 * Module 2 -- publishes a rolling-window [MobilitySummary] describing the
 * phone's recent mobility.
 *
 * Cadence contract: implementations emit on a fixed 60-second cadence at
 * minimum, and may additionally emit sooner whenever a real activity
 * transition is observed (see [RealActivityProvider]). Callers should not
 * assume a stricter cadence than "at least once a minute."
 */
interface ActivityProvider {
    val mobilitySummary: Flow<MobilitySummary>
}
