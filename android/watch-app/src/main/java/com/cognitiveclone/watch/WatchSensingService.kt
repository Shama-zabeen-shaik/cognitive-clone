package com.cognitiveclone.watch

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.BatteryManager
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import android.provider.Settings
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import org.json.JSONObject

data class WatchUiState(
    val serviceActive: Boolean = false,
    val connection: WatchSocketClient.ConnectionState = WatchSocketClient.ConnectionState.DISCONNECTED,
    val queueSize: Int = 0,
    val activityLevel: Double = 0.0,
    val skinTemperatureTrend: String = "calibrating",
    val skinTemperatureCelsius: Float? = null,
    val skinTemperatureStatus: String = "starting",
    val baselineMaturity: Double = 0.0,
    val heartRateBpm: Double? = null,
    val heartRateQuality: Double = 0.0,
    val heartRateStatus: String = "ppg_api_unavailable",
    val ppgSensorName: String? = null,
    val batteryLevel: Double? = null,
    val lastUpdateMs: Long? = null,
    val intervention: String? = null,
)

class WatchSensingService : Service(), SensorEventListener, WatchSocketClient.Listener {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private lateinit var sensorManager: SensorManager
    private lateinit var socketClient: WatchSocketClient
    private lateinit var haptics: WatchHaptics
    private val accumulator = WatchFeatureAccumulator()
    private val heartRateEstimator = PpgHeartRateEstimator()
    private lateinit var ppgAdapter: PpgSensorAdapter
    private lateinit var healthServicesHeartRate: HealthServicesHeartRateSource
    private lateinit var samsungSkinTemperature: SamsungSkinTemperatureSource
    private var rawPpgRegistered = false
    private var emitter: Job? = null
    private lateinit var deviceId: String
    private var sequence = 0L
    @Volatile private var latestSkinTemperature: Float? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, notification("Starting private sensing…"))

        deviceId = "watch-${Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID)}"
        sequence = getSharedPreferences("watch_state", MODE_PRIVATE).getLong("sequence", 0L)
        sensorManager = getSystemService(SensorManager::class.java)
        ppgAdapter = PpgSensorAdapter(sensorManager)
        healthServicesHeartRate = HealthServicesHeartRateSource(this)
        healthServicesHeartRate.start()
        samsungSkinTemperature = SamsungSkinTemperatureSource(this)
        samsungSkinTemperature.start()
        haptics = WatchHaptics(this)
        val ppgRegistered = registerVerifiedSensors()
        rawPpgRegistered = ppgRegistered
        val primaryEndpoint = WatchEndpointStore(this).primaryEndpoint()
        socketClient = WatchSocketClient(
            context = this,
            deviceId = deviceId,
            endpoints = listOf(primaryEndpoint, DEFAULT_ENDPOINT),
            ppgSensorInfo = ppgAdapter.info.takeIf { ppgRegistered },
            processedHeartRateAvailable = true,
            listener = this,
        )
        socketClient.connect()
        _state.value = _state.value.copy(
            serviceActive = true,
            ppgSensorName = ppgAdapter.info?.name,
            heartRateStatus = "checking_heart_rate",
        )
        startEmitter()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) stopSelf()
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        emitter?.cancel()
        healthServicesHeartRate.stop()
        samsungSkinTemperature.stop()
        sensorManager.unregisterListener(this)
        socketClient.stop()
        haptics.cancel()
        scope.cancel()
        _state.value = _state.value.copy(
            serviceActive = false,
            connection = WatchSocketClient.ConnectionState.DISCONNECTED,
        )
        super.onDestroy()
    }

    private fun registerVerifiedSensors(): Boolean {
        sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)?.let {
            sensorManager.registerListener(this, it, 40_000, 1_000_000)
        }
        sensorManager.getSensorList(Sensor.TYPE_ALL)
            .firstOrNull { it.stringType == SKIN_TEMPERATURE_TYPE && !it.name.contains("Wakeup", true) }
            ?.let { sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_NORMAL) }
        return ppgAdapter.register(this)
    }

    override fun onSensorChanged(event: SensorEvent) {
        val now = System.currentTimeMillis()
        val elapsedMs = event.timestamp / 1_000_000L
        when {
            event.sensor.type == Sensor.TYPE_ACCELEROMETER && event.values.size >= 3 -> {
                accumulator.addAcceleration(now, event.values[0], event.values[1], event.values[2])
                heartRateEstimator.addAcceleration(elapsedMs, event.values[0], event.values[1], event.values[2])
            }
            ppgAdapter.isPpgEvent(event) -> ppgAdapter.sample(event)?.let {
                heartRateEstimator.addPpgSample(elapsedMs, it)
            }
            event.sensor.stringType == SKIN_TEMPERATURE_TYPE && event.values.isNotEmpty() ->
                latestSkinTemperature = event.values[0].also {
                    accumulator.addSkinTemperature(now, it)
                }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    private fun startEmitter() {
        emitter = scope.launch {
            var heartbeatCounter = 0
            while (isActive) {
                delay(FEATURE_INTERVAL_MS)
                val now = System.currentTimeMillis()
                val samsungTemperature = samsungSkinTemperature.reading()
                samsungTemperature.celsius?.let { latestSkinTemperature = it }
                latestSkinTemperature?.let { accumulator.addSkinTemperature(now, it) }
                val displayedSkinTemperature = if (Build.MANUFACTURER.equals("samsung", true)) {
                    samsungTemperature.celsius
                } else {
                    latestSkinTemperature
                }
                val features = accumulator.snapshot(now)
                val platformHeartRate = healthServicesHeartRate.estimate(SystemClock.elapsedRealtime())
                val heartRate = if (
                    healthServicesHeartRate.canFallBackToRawPpg() && rawPpgRegistered
                ) {
                    heartRateEstimator.estimate(SystemClock.elapsedRealtime())
                } else platformHeartRate
                val battery = readBattery()
                sequence += 1
                getSharedPreferences("watch_state", MODE_PRIVATE).edit().putLong("sequence", sequence).apply()
                socketClient.enqueueFeature(
                    WatchProtocol.featureTemplate(
                        deviceId = deviceId,
                        sequence = sequence,
                        features = features,
                        heartRate = heartRate,
                        batteryLevel = battery.first,
                        charging = battery.second,
                    )
                )
                heartbeatCounter += 1
                if (heartbeatCounter >= 4) {
                    heartbeatCounter = 0
                    socketClient.sendHeartbeat(battery.first)
                }
                _state.value = _state.value.copy(
                    activityLevel = features.activityLevel,
                    skinTemperatureTrend = features.skinTempTrend,
                    skinTemperatureCelsius = displayedSkinTemperature,
                    skinTemperatureStatus = samsungTemperature.status,
                    baselineMaturity = features.baselineMaturity,
                    heartRateBpm = heartRate.bpm,
                    heartRateQuality = heartRate.signalQuality,
                    heartRateStatus = heartRate.status,
                    batteryLevel = battery.first,
                    lastUpdateMs = now,
                )
            }
        }
    }

    private fun readBattery(): Pair<Double?, Boolean?> {
        val intent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return null to null
        val level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        val status = intent.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
        val normalized = if (level >= 0 && scale > 0) level.toDouble() / scale else null
        val charging = when (status) {
            BatteryManager.BATTERY_STATUS_CHARGING, BatteryManager.BATTERY_STATUS_FULL -> true
            BatteryManager.BATTERY_STATUS_DISCHARGING, BatteryManager.BATTERY_STATUS_NOT_CHARGING -> false
            else -> null
        }
        return normalized to charging
    }

    override fun onConnectionState(state: WatchSocketClient.ConnectionState) {
        _state.value = _state.value.copy(connection = state)
        val text = when (state) {
            WatchSocketClient.ConnectionState.LIVE -> "Live • private on-watch features"
            WatchSocketClient.ConnectionState.REGISTERING -> "Authenticating watch…"
            WatchSocketClient.ConnectionState.CONNECTING -> "Connecting securely…"
            WatchSocketClient.ConnectionState.DISCONNECTED -> "Offline • buffering locally"
        }
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, notification(text))
    }

    override fun onQueueSizeChanged(size: Int) {
        _state.value = _state.value.copy(queueSize = size)
    }

    override fun onCommand(command: JSONObject) {
        val commandId = command.optString("commandId")
        val type = command.optString("interventionType")
        if (type == "CANCEL") {
            haptics.cancel()
            socketClient.sendCommandAck(commandId, "CANCELLED", "Cancelled on ${Build.MODEL}")
            _state.value = _state.value.copy(intervention = null)
            return
        }

        socketClient.sendCommandAck(commandId, "ACCEPTED", "Accepted by physical ${Build.MODEL}")
        _state.value = _state.value.copy(intervention = type)
        val started = haptics.play(command) {
            socketClient.sendCommandAck(commandId, "COMPLETED", "Physical haptic timeline completed")
            _state.value = _state.value.copy(intervention = null)
        }
        if (started) {
            socketClient.sendCommandAck(commandId, "STARTED", "Physical haptic actuator started")
        } else {
            socketClient.sendCommandAck(commandId, "FAILED", "No usable vibrator was available")
            _state.value = _state.value.copy(intervention = null)
        }
    }

    private fun notification(text: String): Notification {
        val launchIntent = Intent(this, MainActivity::class.java)
        val pending = PendingIntent.getActivity(
            this, 0, launchIntent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_popup_sync)
            .setContentTitle("Seventh Sense is active")
            .setContentText(text)
            .setContentIntent(pending)
            .setOngoing(true)
            .setSilent(true)
            .build()
    }

    private fun createNotificationChannel() {
        val channel = NotificationChannel(CHANNEL_ID, "Private sensing", NotificationManager.IMPORTANCE_LOW)
        channel.description = "Keeps verified watch sensing active"
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    companion object {
        const val ACTION_STOP = "com.cognitiveclone.watch.STOP"
        const val DEFAULT_ENDPOINT = "ws://127.0.0.1:8420/api/v1/devices/watch/ws"
        private const val CHANNEL_ID = "seventh_sense_watch"
        private const val NOTIFICATION_ID = 6100
        private const val FEATURE_INTERVAL_MS = 5_000L
        private const val SKIN_TEMPERATURE_TYPE = "qti.sensor.skin_temp"
        private val _state = MutableStateFlow(WatchUiState())
        val state = _state.asStateFlow()

        fun start(context: Context) {
            context.startForegroundService(Intent(context, WatchSensingService::class.java))
        }

        fun stop(context: Context) {
            context.startService(Intent(context, WatchSensingService::class.java).setAction(ACTION_STOP))
        }
    }
}
