package com.cognitiveclone.phone.core.sensing.environment.di

import com.cognitiveclone.phone.core.sensing.environment.devicecontext.DeviceContextProvider
import com.cognitiveclone.phone.core.sensing.environment.devicecontext.RealDeviceContextProvider
import com.cognitiveclone.phone.core.sensing.environment.location.RealSemanticLocationProvider
import com.cognitiveclone.phone.core.sensing.environment.location.SemanticLocationProvider
import com.cognitiveclone.phone.core.sensing.environment.notifications.NotificationLoadProvider
import com.cognitiveclone.phone.core.sensing.environment.notifications.RealNotificationLoadProvider
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Qualifier

/**
 * Marks the injected development-diagnostics toggle consumed by
 * [RealSemanticLocationProvider]. Off by default (see
 * [SensingEnvironmentConfigModule]) -- flip only for a local diagnostics
 * build variant, and see
 * [com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot.rawCoordinates]'s
 * own KDoc for why this must never be on in a build that talks to the server.
 */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class DevelopmentDiagnosticsEnabled

/** Binds each Module 5/6/7 provider interface to its real, on-device implementation. */
@Module
@InstallIn(SingletonComponent::class)
abstract class SensingEnvironmentBindingsModule {

    @Binds
    abstract fun bindNotificationLoadProvider(impl: RealNotificationLoadProvider): NotificationLoadProvider

    @Binds
    abstract fun bindSemanticLocationProvider(impl: RealSemanticLocationProvider): SemanticLocationProvider

    @Binds
    abstract fun bindDeviceContextProvider(impl: RealDeviceContextProvider): DeviceContextProvider
}

@Module
@InstallIn(SingletonComponent::class)
object SensingEnvironmentConfigModule {

    @Provides
    @DevelopmentDiagnosticsEnabled
    fun provideDevelopmentDiagnosticsEnabled(): Boolean = false
}
