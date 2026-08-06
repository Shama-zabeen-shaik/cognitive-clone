package com.cognitiveclone.watch

import android.content.Context
import android.os.Build
import android.os.SystemClock

data class SkinTemperatureReading(
    val celsius: Float?,
    val ambientCelsius: Float?,
    val status: String,
    val sdkStatus: Int?,
)

internal interface SkinTemperatureBackend {
    fun start()
    fun stop()
    fun reading(nowElapsedMs: Long): SkinTemperatureReading
    fun isTrackerAvailable(): Boolean
}

/** Loads Samsung's authenticated SDK adapter only when its local AAR is present. */
class SamsungSkinTemperatureSource(context: Context) {
    private val backend: SkinTemperatureBackend = if (Build.MANUFACTURER.equals("samsung", true)) {
        runCatching {
            Class.forName(BACKEND_CLASS)
                .getDeclaredConstructor(Context::class.java)
                .newInstance(context.applicationContext) as SkinTemperatureBackend
        }.getOrElse { UnavailableSkinTemperatureBackend("sdk_missing") }
    } else {
        UnavailableSkinTemperatureBackend("unsupported")
    }

    fun start() = backend.start()
    fun stop() = backend.stop()
    fun reading(nowElapsedMs: Long = SystemClock.elapsedRealtime()) = backend.reading(nowElapsedMs)
    fun isTrackerAvailable() = backend.isTrackerAvailable()

    private companion object {
        const val BACKEND_CLASS = "com.cognitiveclone.watch.SamsungSkinTemperatureBackend"
    }
}

private class UnavailableSkinTemperatureBackend(private val status: String) : SkinTemperatureBackend {
    override fun start() = Unit
    override fun stop() = Unit
    override fun reading(nowElapsedMs: Long) = SkinTemperatureReading(null, null, status, null)
    override fun isTrackerAvailable() = false
}
