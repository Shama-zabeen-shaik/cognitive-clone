package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import android.Manifest
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.os.BatteryManager
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.core.model.domain.DeviceContextSnapshot
import com.cognitiveclone.phone.core.model.domain.NetworkType
import com.cognitiveclone.phone.core.model.domain.ThermalStatus
import dagger.hilt.android.qualifiers.ApplicationContext
import java.time.LocalTime
import java.util.TimeZone
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.merge
import kotlinx.coroutines.flow.onStart

/**
 * Real Module 7 provider. Recomputes on `ACTION_BATTERY_CHANGED`,
 * `ACTION_POWER_CONNECTED`, `ACTION_POWER_DISCONNECTED`, and
 * connectivity-changed broadcasts, plus a [POLL_INTERVAL_MS] fixed-interval
 * poll that catches signals with no broadcast of their own (brightness, Do
 * Not Disturb, thermal status). No field here needs a runtime permission
 * grant; every read is wrapped so a failure degrades that one field to its
 * safe default (false/UNKNOWN/null) instead of crashing the whole snapshot.
 */
@Singleton
class RealDeviceContextProvider @Inject constructor(
    @ApplicationContext private val context: Context,
) : DeviceContextProvider {

    override val snapshot: Flow<DeviceContextSnapshot> =
        merge(broadcastTriggeredSnapshots(), pollTriggeredSnapshots())
            .onStart { emit(buildSnapshot()) }

    private fun broadcastTriggeredSnapshots(): Flow<DeviceContextSnapshot> = callbackFlow {
        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_BATTERY_CHANGED)
            addAction(Intent.ACTION_POWER_CONNECTED)
            addAction(Intent.ACTION_POWER_DISCONNECTED)
            @Suppress("DEPRECATION")
            addAction(ConnectivityManager.CONNECTIVITY_ACTION)
        }
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(receiverContext: Context, intent: Intent) {
                trySend(buildSnapshot())
            }
        }
        ContextCompat.registerReceiver(context, receiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)
        awaitClose { context.unregisterReceiver(receiver) }
    }

    private fun pollTriggeredSnapshots(): Flow<DeviceContextSnapshot> = flow {
        while (true) {
            delay(POLL_INTERVAL_MS)
            emit(buildSnapshot())
        }
    }

    private fun buildSnapshot(): DeviceContextSnapshot {
        val now = System.currentTimeMillis()
        val localTime = LocalTime.now()
        return DeviceContextSnapshot(
            timestampEpochMs = now,
            batteryPercent = batteryPercent(),
            isCharging = isCharging(),
            isPowerSaveMode = isPowerSaveMode(),
            isHeadphonesConnected = isHeadphonesConnected(),
            isBluetoothAudioConnected = isBluetoothAudioConnected(),
            networkType = networkType(),
            isWifiEnabled = isWifiEnabled(),
            isDoNotDisturbOn = isDoNotDisturbOn(),
            brightnessBucket = DeviceContextBuckets.brightnessBucket(rawBrightness()),
            thermalStatus = thermalStatus(),
            orientation = DeviceContextBuckets.orientationFrom(context.resources.configuration.orientation),
            timeZoneOffsetMinutes = TimeZone.getDefault().getOffset(now) / 60_000,
            localTimeBucket = DeviceContextBuckets.localTimeBucket(localTime.hour),
        )
    }

    private fun stickyBatteryIntent(): Intent? =
        context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))

    private fun batteryPercent(): Int = runCatching {
        val batteryIntent = stickyBatteryIntent() ?: return@runCatching -1
        val level = batteryIntent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = batteryIntent.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        if (level < 0 || scale <= 0) -1 else (level * 100) / scale
    }.getOrDefault(-1)

    private fun isCharging(): Boolean = runCatching {
        val status = stickyBatteryIntent()?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
        status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL
    }.getOrDefault(false)

    private fun isPowerSaveMode(): Boolean =
        runCatching { powerManager().isPowerSaveMode }.getOrDefault(false)

    private fun isHeadphonesConnected(): Boolean = runCatching {
        audioManager().getDevices(AudioManager.GET_DEVICES_OUTPUTS).any { device ->
            device.type == AudioDeviceInfo.TYPE_WIRED_HEADPHONES ||
                device.type == AudioDeviceInfo.TYPE_WIRED_HEADSET ||
                device.type == AudioDeviceInfo.TYPE_USB_HEADSET
        }
    }.getOrDefault(false)

    private fun isBluetoothAudioConnected(): Boolean {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !granted(Manifest.permission.BLUETOOTH_CONNECT)) {
            return false
        }
        return runCatching {
            audioManager().getDevices(AudioManager.GET_DEVICES_OUTPUTS).any { device ->
                device.type == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP || device.type == AudioDeviceInfo.TYPE_BLUETOOTH_SCO
            }
        }.getOrDefault(false)
    }

    private fun networkType(): NetworkType = runCatching {
        val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val network = connectivityManager.activeNetwork ?: return@runCatching NetworkType.NONE
        val capabilities = connectivityManager.getNetworkCapabilities(network) ?: return@runCatching NetworkType.UNKNOWN
        when {
            capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> NetworkType.WIFI
            capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> NetworkType.CELLULAR
            else -> NetworkType.UNKNOWN
        }
    }.getOrDefault(NetworkType.UNKNOWN)

    private fun isWifiEnabled(): Boolean = runCatching {
        val wifiManager = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        wifiManager.isWifiEnabled
    }.getOrDefault(false)

    private fun isDoNotDisturbOn(): Boolean? = runCatching {
        val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (!notificationManager.isNotificationPolicyAccessGranted) return@runCatching null
        notificationManager.currentInterruptionFilter != NotificationManager.INTERRUPTION_FILTER_ALL
    }.getOrNull()

    private fun rawBrightness(): Int? = runCatching {
        Settings.System.getInt(context.contentResolver, Settings.System.SCREEN_BRIGHTNESS)
    }.getOrNull()

    private fun thermalStatus(): ThermalStatus = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
        runCatching { DeviceContextBuckets.thermalStatusFrom(powerManager().currentThermalStatus) }
            .getOrDefault(ThermalStatus.UNKNOWN)
    } else {
        ThermalStatus.UNKNOWN
    }

    private fun powerManager() = context.getSystemService(Context.POWER_SERVICE) as PowerManager
    private fun audioManager() = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    private fun granted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED

    private companion object {
        const val POLL_INTERVAL_MS = 5 * 60_000L
    }
}
