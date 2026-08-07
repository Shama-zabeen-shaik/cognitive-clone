package com.cognitiveclone.watch

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Color
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationEffect
import android.os.Vibrator
import android.provider.Settings
import android.net.wifi.WifiManager
import androidx.core.app.NotificationCompat
import java.util.ArrayDeque
import kotlin.math.sqrt

class WatchSensingService : Service(), SensorEventListener {
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var sensorManager: SensorManager
    private lateinit var health: SamsungHealthSource
    private lateinit var socket: WatchSocketClient
    private lateinit var wifiLock: WifiManager.WifiLock
    private val motion = ArrayDeque<Double>()
    private var capabilities: List<SensorCapability> = emptyList()
    private var lastMotionAt = System.currentTimeMillis()
    private var heartRate: Double? = null
    private var heartRateQuality = 0.0
    private var heartRateBaseline: Double? = null
    private var wristTemperature: Double? = null
    private var wristTemperatureQuality = 0.0
    private var wristTemperatureBaseline: Double? = null
    private var baselineSamples = 0
    private var sequence = 0L
    private var interventionActive = false
    private var interventionCommandId: String? = null
    private var interventionAcknowledge: ((String, String) -> Unit)? = null
    private var interventionCompletion: Runnable? = null
    private var interventionWakeLock: PowerManager.WakeLock? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, notification("Connecting securely"))

        // Direct Wi-Fi is the development transport. Keep the radio awake only
        // while the user-visible foreground sensing service is running.
        @Suppress("DEPRECATION")
        wifiLock = getSystemService(WifiManager::class.java)
            .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "SeventhSense:LiveWifi")
            .apply {
                setReferenceCounted(false)
                acquire()
            }

        sensorManager = getSystemService(SensorManager::class.java)
        sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)?.let {
            sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_NORMAL)
        }

        health = SamsungHealthSource(
            this,
            onHeartRate = { value, quality ->
                heartRate = value
                heartRateQuality = quality
                heartRateBaseline = updateBaseline(heartRateBaseline, value)
                baselineSamples++
                publishStatus()
            },
            onWristTemperature = { value, quality ->
                wristTemperature = value
                wristTemperatureQuality = quality
                wristTemperatureBaseline = updateBaseline(wristTemperatureBaseline, value)
                baselineSamples++
                publishStatus()
            },
            onCapabilities = { verified ->
                capabilities = verified
                publishStatus()
            },
        )
        health.start()

        val androidId = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID)
        val deviceId = "watch-${androidId.takeLast(12)}"
        socket = WatchSocketClient(
            WatchEndpointStore(this).primaryEndpoint(),
            deviceId,
            capabilities = { capabilities },
            onState = { state ->
                statusPreferences().edit().putString(KEY_CONNECTION, state).apply()
                getSystemService(NotificationManager::class.java).notify(
                    NOTIFICATION_ID,
                    notification(if (state == "LIVE") "Live · protected" else state.lowercase().replaceFirstChar(Char::uppercase)),
                )
            },
            onCommand = ::handleCommand,
        )
        socket.connect()
        handler.post(transmitLoop)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        getSystemService(Vibrator::class.java).cancel()
        interventionWakeLock?.let { if (it.isHeld) it.release() }
        setInterventionState(false)
        sensorManager.unregisterListener(this)
        health.stop()
        socket.stop()
        if (::wifiLock.isInitialized && wifiLock.isHeld) wifiLock.release()
        statusPreferences().edit().putString(KEY_CONNECTION, "OFFLINE").apply()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START_BREATHING -> startIntervention("GUIDED_BREATHING", 60, null, null)
            ACTION_CANCEL_INTERVENTION -> cancelIntervention("Stopped on watch")
        }
        return START_STICKY
    }

    override fun onSensorChanged(event: SensorEvent) {
        val magnitude = sqrt(event.values.sumOf { (it * it).toDouble() })
        val normalized = (kotlin.math.abs(magnitude - SensorManager.GRAVITY_EARTH) / 6.0).coerceIn(0.0, 1.0)
        motion.addLast(normalized)
        while (motion.size > 120) motion.removeFirst()
        if (normalized > 0.08) lastMotionAt = System.currentTimeMillis()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    private val transmitLoop = object : Runnable {
        override fun run() {
            val values = motion.toList()
            val activity = if (values.isEmpty()) 0.0 else values.average().coerceIn(0.0, 1.0)
            val variance = if (values.size < 2) 0.0 else {
                val mean = values.average()
                values.sumOf { (it - mean) * (it - mean) } / values.size
            }
            val snapshot = WatchSnapshot(
                activity = activity,
                activityConfidence = if (values.size >= 20) 0.9 else values.size / 20.0,
                motionVariability = (variance * 8.0).coerceIn(0.0, 1.0),
                stillnessMinutes = (System.currentTimeMillis() - lastMotionAt) / 60_000.0,
                heartRateBpm = heartRate,
                heartRateBaseline = heartRateBaseline,
                heartRateQuality = heartRateQuality,
                wristTemperatureC = wristTemperature,
                wristTemperatureBaselineC = wristTemperatureBaseline,
                wristTemperatureQuality = wristTemperatureQuality,
                battery = batteryLevel(),
                baselineMaturity = (baselineSamples / 180.0).coerceIn(0.0, 1.0),
                interventionActive = interventionActive,
            )
            socket.sendSnapshot(++sequence, snapshot)
            socket.sendHeartbeat(snapshot.battery)
            publishStatus()
            handler.postDelayed(this, 15_000)
        }
    }

    private fun updateBaseline(previous: Double?, sample: Double): Double =
        previous?.let { (it * 0.98) + (sample * 0.02) } ?: sample

    private fun batteryLevel(): Double? {
        val battery = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return null
        val level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = battery.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        return if (level >= 0 && scale > 0) level.toDouble() / scale else null
    }

    private fun handleCommand(command: org.json.JSONObject, acknowledge: (String, String) -> Unit) {
        val type = command.optString("interventionType")
        if (type == "CANCEL") {
            cancelIntervention("Stopped from desktop")
            acknowledge("CANCELLED", "Physical haptic actuator stopped")
            return
        }
        acknowledge("ACCEPTED", "Command received by physical watch")
        val duration = command.optInt("durationSeconds", 30).coerceIn(5, 180)
        startIntervention(type, duration, command.optString("commandId"), acknowledge)
    }

    private fun startIntervention(
        type: String,
        durationSeconds: Int,
        commandId: String?,
        acknowledge: ((String, String) -> Unit)?,
    ) {
        if (interventionActive) cancelIntervention("Replaced by a new reset")
        interventionActive = true
        interventionCommandId = commandId
        interventionAcknowledge = acknowledge
        val effectiveDurationSeconds = if (type == "GUIDED_BREATHING") {
            if (durationSeconds <= 48) 48 else 60
        } else {
            durationSeconds
        }
        val now = System.currentTimeMillis()
        statusPreferences().edit()
            .putBoolean(KEY_INTERVENTION_ACTIVE, true)
            .putString(KEY_INTERVENTION_TYPE, type)
            .putLong(KEY_INTERVENTION_STARTED_AT, now)
            .putLong(KEY_INTERVENTION_ENDS_AT, now + effectiveDurationSeconds * 1_000L)
            .apply()

        val effect = if (Build.VERSION.SDK_INT >= 31) {
            VibrationEffect.createWaveform(longArrayOf(0, 180, 3_820, 120, 3_880, 260, 3_740), 0)
        } else {
            @Suppress("DEPRECATION")
            VibrationEffect.createWaveform(longArrayOf(0, 180, 3_820, 120, 3_880, 260, 3_740), 0)
        }
        getSystemService(Vibrator::class.java).vibrate(effect)
        acknowledge?.invoke("STARTED", "Physical haptic actuator and watch guidance started")
        wakeForGuidance()
        showInterventionUi()
        getSystemService(NotificationManager::class.java).notify(
            NOTIFICATION_ID,
            notification("Guided reset in progress · tap to view"),
        )
        interventionCompletion = Runnable {
            getSystemService(Vibrator::class.java).cancel()
            interventionAcknowledge?.invoke("COMPLETED", "Guided reset completed on physical watch")
            setInterventionState(false)
        }.also { handler.postDelayed(it, effectiveDurationSeconds * 1_000L) }
    }

    private fun cancelIntervention(detail: String) {
        interventionCompletion?.let(handler::removeCallbacks)
        interventionCompletion = null
        getSystemService(Vibrator::class.java).cancel()
        interventionAcknowledge?.invoke("CANCELLED", detail)
        setInterventionState(false)
    }

    private fun setInterventionState(active: Boolean) {
        interventionActive = active
        if (!active) {
            interventionWakeLock?.let { if (it.isHeld) it.release() }
            interventionWakeLock = null
            interventionCommandId = null
            interventionAcknowledge = null
            interventionCompletion = null
        }
        statusPreferences().edit().putBoolean(KEY_INTERVENTION_ACTIVE, active).apply()
        if (!active) getSystemService(NotificationManager::class.java).cancel(GUIDANCE_NOTIFICATION_ID)
    }

    @Suppress("DEPRECATION")
    private fun wakeForGuidance() {
        interventionWakeLock?.let { if (it.isHeld) it.release() }
        interventionWakeLock = getSystemService(PowerManager::class.java).newWakeLock(
            PowerManager.SCREEN_BRIGHT_WAKE_LOCK or
                PowerManager.ACQUIRE_CAUSES_WAKEUP or
                PowerManager.ON_AFTER_RELEASE,
            "SeventhSense:GuidanceWake",
        ).apply {
            setReferenceCounted(false)
            acquire(10_000L)
        }
    }

    private fun showInterventionUi() {
        getSystemService(NotificationManager::class.java).notify(
            GUIDANCE_NOTIFICATION_ID,
            guidanceNotification(),
        )
        runCatching {
            startActivity(
                Intent(this, MainActivity::class.java).addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT,
                ),
            )
        }
    }

    private fun publishStatus() {
        statusPreferences().edit()
            .putString(KEY_HEART_RATE, heartRate?.let { "${it.toInt()} bpm" } ?: "Awaiting clean contact")
            .putString(KEY_TEMPERATURE, wristTemperature?.let { "%.1f °C wrist".format(it) } ?: "Awaiting supported sensor")
            .putString(KEY_PROVENANCE, capabilities.firstOrNull { it.name == "skin_temperature" }?.state ?: "checking")
            .apply()
    }

    private fun statusPreferences() = getSharedPreferences(STATUS_PREFERENCES, Context.MODE_PRIVATE)

    private fun notification(detail: String): android.app.Notification {
        val intent = PendingIntent.getActivity(
            this,
            0,
            Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_menu_compass)
            .setContentTitle("Seventh Sense")
            .setContentText(detail)
            .setColor(Color.rgb(142, 240, 209))
            .setContentIntent(intent)
            .setOngoing(true)
            .build()
    }

    private fun guidanceNotification(): android.app.Notification {
        val guidanceIntent = PendingIntent.getActivity(
            this,
            1,
            Intent(this, MainActivity::class.java).addFlags(
                Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT,
            ),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        return NotificationCompat.Builder(this, GUIDANCE_CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_menu_compass)
            .setContentTitle("Breathe with Seventh Sense")
            .setContentText("Guidance is ready")
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setContentIntent(guidanceIntent)
            .setFullScreenIntent(guidanceIntent, true)
            .setOngoing(true)
            .build()
    }

    private fun createNotificationChannel() {
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL_ID, "Live sensing", NotificationManager.IMPORTANCE_LOW),
        )
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(
                GUIDANCE_CHANNEL_ID,
                "Guided resets",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "Shows guidance only after a user starts a reset"
                setSound(null, null)
                enableVibration(false)
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
            },
        )
    }

    companion object {
        const val DEFAULT_ENDPOINT = "ws://192.168.1.81:8420/api/v1/devices/watch/ws"
        const val STATUS_PREFERENCES = "watch_live_status"
        const val KEY_CONNECTION = "connection"
        const val KEY_HEART_RATE = "heart_rate"
        const val KEY_TEMPERATURE = "temperature"
        const val KEY_PROVENANCE = "temperature_provenance"
        const val KEY_INTERVENTION_ACTIVE = "intervention_active"
        const val KEY_INTERVENTION_TYPE = "intervention_type"
        const val KEY_INTERVENTION_STARTED_AT = "intervention_started_at"
        const val KEY_INTERVENTION_ENDS_AT = "intervention_ends_at"
        const val ACTION_START_BREATHING = "com.cognitiveclone.watch.action.START_BREATHING"
        const val ACTION_CANCEL_INTERVENTION = "com.cognitiveclone.watch.action.CANCEL_INTERVENTION"
        private const val CHANNEL_ID = "seventh-sense-live"
        private const val GUIDANCE_CHANNEL_ID = "seventh-sense-guidance"
        private const val NOTIFICATION_ID = 17
        private const val GUIDANCE_NOTIFICATION_ID = 18
    }
}
