package com.cognitiveclone.phone.core.sensing.behavior.di

import javax.inject.Qualifier

/**
 * Gates [com.cognitiveclone.phone.core.sensing.behavior.interaction.RealScreenInteractionProvider.rawEvents].
 * Bound to `false` in production (see [SensingBehaviorProvidesModule]) --
 * per-event data is opt-in only, for a future diagnostics screen.
 */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class DebugRawEventsEnabled

/**
 * Gates [com.cognitiveclone.phone.core.model.domain.AppUsageSummary.topPackages].
 * Bound to `false` in production (see [SensingBehaviorProvidesModule]) --
 * package-name reporting is opt-in only, a development setting.
 */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class PackageLevelDiagnosticsEnabled
