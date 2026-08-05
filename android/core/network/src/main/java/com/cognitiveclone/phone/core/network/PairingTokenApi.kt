package com.cognitiveclone.phone.core.network

import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.GET
import javax.inject.Inject
import javax.inject.Singleton

/** `GET /api/v1/devices/pairing-token` response — dev-only REST endpoint. */
@Serializable
data class PairingTokenResponse(
    @SerialName("pairing_token") val pairingToken: String,
)

interface PairingTokenApi {
    @GET("api/v1/devices/pairing-token")
    suspend fun getPairingToken(): PairingTokenResponse
}

/**
 * Small Retrofit/OkHttp client for the one REST call this app makes
 * (everything else is the WebSocket device channel). Builds a fresh
 * Retrofit instance per call because the base URL is user-configurable
 * (host/port live in [ConnectionProfileStore], not a build-time constant).
 */
@Singleton
class PairingTokenClient @Inject constructor(private val okHttpClient: OkHttpClient) {

    suspend fun fetchPairingToken(baseUrl: String): AppResult<String> = try {
        val retrofit = Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttpClient)
            .addConverterFactory(Json { ignoreUnknownKeys = true }.asConverterFactory("application/json".toMediaType()))
            .build()
        val response = retrofit.create(PairingTokenApi::class.java).getPairingToken()
        AppResult.success(response.pairingToken)
    } catch (t: Exception) {
        AppResult.failure(AppError.Network(t.message ?: "Failed to fetch pairing token"))
    }
}
