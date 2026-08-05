package com.cognitiveclone.phone.core.permissions.di

import com.cognitiveclone.phone.core.permissions.AndroidCapabilitySource
import com.cognitiveclone.phone.core.permissions.CapabilitySource
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

@Module
@InstallIn(SingletonComponent::class)
abstract class PermissionsModule {

    @Binds
    abstract fun bindCapabilitySource(impl: AndroidCapabilitySource): CapabilitySource
}
