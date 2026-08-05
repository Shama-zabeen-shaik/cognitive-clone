package com.cognitiveclone.phone.core.sensing.behavior.di

import com.cognitiveclone.phone.core.sensing.behavior.activity.ActivityProvider
import com.cognitiveclone.phone.core.sensing.behavior.activity.RealActivityProvider
import com.cognitiveclone.phone.core.sensing.behavior.interaction.RealScreenInteractionProvider
import com.cognitiveclone.phone.core.sensing.behavior.interaction.ScreenInteractionProvider
import com.cognitiveclone.phone.core.sensing.behavior.usage.AppUsageProvider
import com.cognitiveclone.phone.core.sensing.behavior.usage.RealAppUsageProvider
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/**
 * Binds the real, on-device provider for each sensing signal in this
 * module. The Fake* implementations are intentionally never bound here --
 * they're for tests and demo mode, constructed directly rather than
 * through Hilt.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class SensingBehaviorBindsModule {

    @Binds
    abstract fun bindActivityProvider(impl: RealActivityProvider): ActivityProvider

    @Binds
    abstract fun bindScreenInteractionProvider(impl: RealScreenInteractionProvider): ScreenInteractionProvider

    @Binds
    abstract fun bindAppUsageProvider(impl: RealAppUsageProvider): AppUsageProvider
}

/**
 * Both privacy-sensitive detail flags default to `false` in production DI.
 * Tests and demo-mode code construct the real providers directly with
 * these flags set to `true` rather than overriding the Hilt binding.
 */
@Module
@InstallIn(SingletonComponent::class)
object SensingBehaviorProvidesModule {

    @Provides
    @DebugRawEventsEnabled
    fun provideDebugRawEventsEnabled(): Boolean = false

    @Provides
    @PackageLevelDiagnosticsEnabled
    fun providePackageLevelDiagnosticsEnabled(): Boolean = false
}
