package com.cognitiveclone.phone.core.sensing.environment.location

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.core.sensing.environment.di.DevelopmentDiagnosticsEnabled
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

/**
 * Real Module 6 provider. Gated on [CapabilityNames.LOCATION] being
 * [CapabilityState.OPERATIONAL] -- when it isn't, emits an idle
 * [SemanticPlaceType.UNKNOWN] snapshot rather than touching
 * [FusedLocationProviderClient] at all. Requests location at
 * [LOCATION_UPDATE_INTERVAL_MS] with balanced-power accuracy (minutes,
 * not seconds) -- this is ambient place awareness, not navigation, so it
 * stays deliberately battery-conscious.
 */
@Singleton
class RealSemanticLocationProvider @Inject constructor(
    @ApplicationContext private val context: Context,
    private val capabilityManager: CapabilityManager,
    private val configStore: SemanticPlaceConfigStore,
    @DevelopmentDiagnosticsEnabled private val developmentDiagnosticsEnabled: Boolean,
) : SemanticLocationProvider {

    private val fusedLocationClient: FusedLocationProviderClient by lazy {
        LocationServices.getFusedLocationProviderClient(context)
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    override val snapshot: Flow<SemanticLocationSnapshot> =
        capabilityManager.capabilities
            .map { capabilities -> capabilities[CapabilityNames.LOCATION] == CapabilityState.OPERATIONAL }
            .distinctUntilChanged()
            .flatMapLatest { operational ->
                if (!operational) {
                    flowOf(idleSnapshot())
                } else {
                    combine(locationUpdates(), configStore.configuredPlaces) { location, configuredPlaces ->
                        val placeMatch = SemanticPlaceClassifier.classify(location.latitude, location.longitude, configuredPlaces)
                        buildSemanticLocationSnapshot(
                            latitude = location.latitude,
                            longitude = location.longitude,
                            placeMatch = placeMatch,
                            timestampEpochMs = System.currentTimeMillis(),
                            developmentDiagnosticsEnabled = developmentDiagnosticsEnabled,
                        )
                    }
                }
            }

    @SuppressLint("MissingPermission")
    private fun locationUpdates(): Flow<Location> = callbackFlow {
        val request = LocationRequest.Builder(LOCATION_UPDATE_INTERVAL_MS)
            .setPriority(Priority.PRIORITY_BALANCED_POWER_ACCURACY)
            .setMinUpdateIntervalMillis(LOCATION_UPDATE_INTERVAL_MS)
            .build()
        val callback = object : LocationCallback() {
            override fun onLocationResult(result: LocationResult) {
                result.lastLocation?.let { location -> trySend(location) }
            }
        }
        try {
            fusedLocationClient.requestLocationUpdates(request, callback, context.mainLooper)
        } catch (e: SecurityException) {
            // The capability gate above should prevent this; never crash on a race between the
            // OS revoking access and our own capability state catching up -- just stop quietly.
            close()
            return@callbackFlow
        }
        awaitClose { fusedLocationClient.removeLocationUpdates(callback) }
    }

    private fun idleSnapshot(): SemanticLocationSnapshot = SemanticLocationSnapshot(
        place = SemanticPlace(SemanticPlaceType.UNKNOWN, "Unknown"),
        confidencePercent = 0,
        timestampEpochMs = System.currentTimeMillis(),
        rawCoordinates = null,
    )

    private companion object {
        const val LOCATION_UPDATE_INTERVAL_MS = 5 * 60_000L
    }
}
