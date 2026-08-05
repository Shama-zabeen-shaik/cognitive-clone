package com.cognitiveclone.phone.core.common.di

import com.cognitiveclone.phone.core.common.DefaultDispatcherProvider
import com.cognitiveclone.phone.core.common.DispatcherProvider
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

@Module
@InstallIn(SingletonComponent::class)
abstract class CommonModule {
    @Binds
    abstract fun bindDispatcherProvider(impl: DefaultDispatcherProvider): DispatcherProvider
}
