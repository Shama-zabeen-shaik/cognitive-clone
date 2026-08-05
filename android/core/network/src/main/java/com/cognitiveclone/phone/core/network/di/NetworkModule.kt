package com.cognitiveclone.phone.core.network.di

import com.cognitiveclone.phone.core.network.EncryptedPrefsTokenStore
import com.cognitiveclone.phone.core.network.SecureTokenStore
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object NetworkProvidesModule {

    @Provides
    @Singleton
    fun provideOkHttpClient(): OkHttpClient {
        // BODY level would risk logging notification/message content that
        // rides in event payloads — BASIC only logs method/URL/status/size.
        val logging = HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC }
        return OkHttpClient.Builder()
            .addInterceptor(logging)
            .pingInterval(20, TimeUnit.SECONDS)
            .build()
    }
}

@Module
@InstallIn(SingletonComponent::class)
abstract class NetworkBindsModule {

    @Binds
    abstract fun bindSecureTokenStore(impl: EncryptedPrefsTokenStore): SecureTokenStore
}
