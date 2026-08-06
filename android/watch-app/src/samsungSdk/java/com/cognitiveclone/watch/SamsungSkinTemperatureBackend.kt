package com.cognitiveclone.watch

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import com.samsung.android.service.health.tracking.ConnectionListener
import com.samsung.android.service.health.tracking.HealthTracker
import com.samsung.android.service.health.tracking.HealthTrackerException
import com.samsung.android.service.health.tracking.HealthTrackingService
import com.samsung.android.service.health.tracking.data.DataPoint
import com.samsung.android.service.health.tracking.data.HealthTrackerType
import com.samsung.android.service.health.tracking.data.ValueKey

/** Optional Samsung Health Sensor SDK implementation for continuous wrist skin temperature. */
internal class SamsungSkinTemperatureBackend(context: Context) : SkinTemperatureBackend {
    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())

    @Volatile private var trackingService: HealthTrackingService? = null
    @Volatile private var tracker: HealthTracker? = null
    @Volatile private var started = false
    @Volatile private var trackerAvailable = false
    @Volatile private var latestCelsius: Float? = null
    @Volatile private var latestAmbientCelsius: Float? = null
    @Volatile private var latestElapsedMs: Long? = null
    @Volatile private var latestSdkStatus: Int? = null
    @Volatile private var status = "starting"

    private val trackerListener = object : HealthTracker.TrackerEventListener {
        override fun onDataReceived(points: List<DataPoint>) = points.forEach(::accept)
        override fun onFlushCompleted() = Unit
        override fun onError(error: HealthTracker.TrackerError) {
            status = when (error) {
                HealthTracker.TrackerError.PERMISSION_ERROR -> "permission_error"
                HealthTracker.TrackerError.SDK_POLICY_ERROR -> "sdk_policy_error"
            }
        }
    }

    private val connectionListener = object : ConnectionListener {
        override fun onConnectionSuccess() {
            mainHandler.post { startTracker() }
        }
        override fun onConnectionEnded() {
            trackerAvailable = false
            status = "disconnected"
        }
        override fun onConnectionFailed(error: HealthTrackerException) {
            trackerAvailable = false
            status = when (error.errorCode) {
                HealthTrackerException.OLD_PLATFORM_VERSION -> "old_platform"
                HealthTrackerException.PACKAGE_NOT_INSTALLED -> "platform_missing"
                else -> "connection_error"
            }
        }
    }

    override fun start() {
        if (started) return
        started = true
        status = "connecting"
        mainHandler.post {
            if (!started || trackingService != null) return@post
            trackingService = HealthTrackingService(connectionListener, appContext).also { it.connectService() }
        }
    }

    override fun stop() {
        started = false
        mainHandler.post {
            runCatching { tracker?.unsetEventListener() }
            tracker = null
            trackerAvailable = false
            runCatching { trackingService?.disconnectService() }
            trackingService = null
            status = "stopped"
        }
    }

    override fun reading(nowElapsedMs: Long): SkinTemperatureReading {
        val ageMs = latestElapsedMs?.let { nowElapsedMs - it }
        val fresh = ageMs != null && ageMs in 0..STALE_AFTER_MS
        return SkinTemperatureReading(
            celsius = latestCelsius.takeIf { fresh },
            ambientCelsius = latestAmbientCelsius.takeIf { fresh },
            status = when {
                fresh -> "live"
                latestElapsedMs != null -> "stale"
                trackerAvailable -> "collecting"
                else -> status
            },
            sdkStatus = latestSdkStatus,
        )
    }

    override fun isTrackerAvailable() = trackerAvailable

    private fun startTracker() {
        val service = trackingService ?: return
        runCatching {
            if (HealthTrackerType.SKIN_TEMPERATURE_CONTINUOUS !in
                service.trackingCapability.supportHealthTrackerTypes
            ) {
                trackerAvailable = false
                status = "unsupported"
                return
            }
            tracker = service.getHealthTracker(HealthTrackerType.SKIN_TEMPERATURE_CONTINUOUS).also {
                it.setEventListener(trackerListener)
            }
            trackerAvailable = true
            status = "collecting"
        }.onFailure {
            trackerAvailable = false
            status = "tracker_error"
        }
    }

    private fun accept(point: DataPoint) {
        val sdkStatus = runCatching { point.getValue(ValueKey.SkinTemperatureSet.STATUS) }.getOrNull()
        val objectTemperature = runCatching {
            point.getValue(ValueKey.SkinTemperatureSet.OBJECT_TEMPERATURE)
        }.getOrNull()
        val ambientTemperature = runCatching {
            point.getValue(ValueKey.SkinTemperatureSet.AMBIENT_TEMPERATURE)
        }.getOrNull()

        latestSdkStatus = sdkStatus
        if (objectTemperature == null || !objectTemperature.isFinite() || objectTemperature !in 10f..50f) {
            status = "invalid_measurement"
            return
        }
        latestCelsius = objectTemperature
        latestAmbientCelsius = ambientTemperature?.takeIf { it.isFinite() && it in -20f..60f }
        latestElapsedMs = SystemClock.elapsedRealtime()
        status = "live"
    }

    private companion object {
        const val STALE_AFTER_MS = 30_000L
    }
}
