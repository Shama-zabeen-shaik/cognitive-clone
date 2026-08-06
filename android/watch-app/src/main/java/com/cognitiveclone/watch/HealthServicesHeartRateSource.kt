package com.cognitiveclone.watch

import android.content.Context
import android.os.SystemClock
import androidx.core.content.ContextCompat
import androidx.health.services.client.HealthServices
import androidx.health.services.client.MeasureCallback
import androidx.health.services.client.data.Availability
import androidx.health.services.client.data.DataPointContainer
import androidx.health.services.client.data.DataType
import androidx.health.services.client.data.DeltaDataType

/**
 * Processed BPM supplied by Wear OS Health Services.
 *
 * This is the preferred source on commercial Wear OS watches. Samsung's
 * validated device algorithm remains responsible for converting optical
 * samples into BPM; raw PPG never enters the application.
 */
class HealthServicesHeartRateSource(context: Context) {
    private data class Reading(val elapsedRealtimeMs: Long, val bpm: Double)

    private val measureClient = HealthServices.getClient(context).measureClient
    private val callbackExecutor = ContextCompat.getMainExecutor(context)
    private val baseline = ArrayDeque<Double>()
    private val accepted = ArrayDeque<Reading>()

    @Volatile private var state = State.CHECKING
    @Volatile private var latest: Reading? = null
    private var lastAcceptedTimestamp = Long.MIN_VALUE

    private enum class State { CHECKING, COLLECTING, AVAILABLE, UNAVAILABLE, ERROR }

    private val callback = object : MeasureCallback {
        override fun onRegistered() {
            state = State.COLLECTING
        }

        override fun onRegistrationFailed(throwable: Throwable) {
            state = State.ERROR
        }

        override fun onAvailabilityChanged(
            dataType: DeltaDataType<*, *>,
            availability: Availability,
        ) {
            if (dataType != DataType.HEART_RATE_BPM) return
            state = if (availability.toString().contains("AVAILABLE", ignoreCase = true) &&
                !availability.toString().contains("UNAVAILABLE", ignoreCase = true)
            ) State.COLLECTING else State.UNAVAILABLE
        }

        override fun onDataReceived(data: DataPointContainer) {
            val bpm = data.getData(DataType.HEART_RATE_BPM)
                .lastOrNull()
                ?.value
                ?.takeIf { it.isFinite() && it in MIN_BPM..MAX_BPM }
                ?: return
            latest = Reading(SystemClock.elapsedRealtime(), bpm)
            state = State.AVAILABLE
        }
    }

    fun start() {
        state = State.CHECKING
        val capabilities = measureClient.getCapabilitiesAsync()
        capabilities.addListener(
            {
                val supportsHeartRate = runCatching {
                    DataType.HEART_RATE_BPM in capabilities.get().supportedDataTypesMeasure
                }.getOrElse {
                    state = State.ERROR
                    false
                }
                if (!supportsHeartRate) {
                    if (state != State.ERROR) state = State.UNAVAILABLE
                    return@addListener
                }
                state = State.COLLECTING
                measureClient.registerMeasureCallback(
                    DataType.HEART_RATE_BPM,
                    callbackExecutor,
                    callback,
                )
            },
            callbackExecutor,
        )
    }

    fun stop() {
        runCatching {
            measureClient.unregisterMeasureCallbackAsync(DataType.HEART_RATE_BPM, callback)
        }
    }

    @Synchronized
    fun estimate(nowMs: Long = SystemClock.elapsedRealtime()): HeartRateEstimate {
        val reading = latest
        val maturity = (baseline.size / BASELINE_MATURE_READINGS.toDouble()).coerceIn(0.0, 1.0)
        if (reading == null) return unavailable(maturity, statusForState())

        val ageMs = (nowMs - reading.elapsedRealtimeMs).coerceAtLeast(0L)
        if (ageMs > STALE_AFTER_MS) return unavailable(maturity, "heart_rate_stale")

        if (reading.elapsedRealtimeMs != lastAcceptedTimestamp) {
            accepted.addLast(reading)
            baseline.addLast(reading.bpm)
            lastAcceptedTimestamp = reading.elapsedRealtimeMs
            while (accepted.size > TREND_HISTORY_LIMIT) accepted.removeFirst()
            while (baseline.size > BASELINE_HISTORY_LIMIT) baseline.removeFirst()
        }

        val prior = accepted.dropLast(1).takeLast(TREND_LOOKBACK).map { it.bpm }
        val priorAverage = prior.takeIf { it.isNotEmpty() }?.average()
        val trend = when {
            priorAverage == null -> "stable"
            reading.bpm - priorAverage > TREND_THRESHOLD_BPM -> "rising"
            reading.bpm - priorAverage < -TREND_THRESHOLD_BPM -> "falling"
            else -> "stable"
        }
        val currentMaturity = (baseline.size / BASELINE_MATURE_READINGS.toDouble()).coerceIn(0.0, 1.0)
        val relative = if (currentMaturity >= MIN_BASELINE_MATURITY) {
            reading.bpm - baseline.median()
        } else null
        val freshness = (1.0 - ageMs / STALE_AFTER_MS.toDouble()).coerceIn(0.0, 1.0)

        return HeartRateEstimate(
            bpm = reading.bpm,
            trend = trend,
            relativeToBaseline = relative,
            signalQuality = freshness,
            baselineMaturity = currentMaturity,
            sampleCoverage = freshness,
            status = "health_services_live",
        )
    }

    fun canFallBackToRawPpg(): Boolean = state == State.UNAVAILABLE || state == State.ERROR

    private fun statusForState(): String = when (state) {
        State.CHECKING -> "checking_heart_rate"
        State.COLLECTING, State.AVAILABLE -> "collecting_heart_rate"
        State.UNAVAILABLE -> "health_services_unavailable"
        State.ERROR -> "health_services_error"
    }

    private fun unavailable(maturity: Double, status: String) = HeartRateEstimate(
        bpm = null,
        trend = "unavailable",
        relativeToBaseline = null,
        signalQuality = 0.0,
        baselineMaturity = maturity,
        sampleCoverage = 0.0,
        status = status,
    )

    private fun Collection<Double>.median(): Double {
        val sorted = sorted()
        val middle = sorted.size / 2
        return if (sorted.size % 2 == 0) {
            (sorted[middle - 1] + sorted[middle]) / 2.0
        } else sorted[middle]
    }

    companion object {
        private const val MIN_BPM = 30.0
        private const val MAX_BPM = 240.0
        private const val STALE_AFTER_MS = 20_000L
        private const val TREND_THRESHOLD_BPM = 3.0
        private const val TREND_LOOKBACK = 3
        private const val TREND_HISTORY_LIMIT = 12
        private const val BASELINE_MATURE_READINGS = 60
        private const val BASELINE_HISTORY_LIMIT = 720
        private const val MIN_BASELINE_MATURITY = 0.30
    }
}
