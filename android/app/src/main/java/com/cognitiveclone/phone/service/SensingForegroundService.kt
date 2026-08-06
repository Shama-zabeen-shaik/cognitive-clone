package com.cognitiveclone.phone.service

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.MainActivity
import com.cognitiveclone.phone.R
import com.cognitiveclone.phone.core.model.protocol.CommandType
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.sensing.SensingCoordinator
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch

/**
 * Module 12's required visible-notification foreground service: sensing
 * (Modules 2-7) only ever runs while this service -- and its persistent,
 * user-visible notification -- is alive. Starting/stopping this service
 * *is* "stop sensing" from the user's perspective (Settings screen).
 *
 * `dataSync` foreground service type: this service's actual work is
 * reading local sensors/APIs and syncing derived scores to the laptop
 * backend, not user-facing media/location-tracking work with a more
 * specific FGS type.
 */
@AndroidEntryPoint
class SensingForegroundService : Service() {

    @Inject
    lateinit var sensingCoordinator: SensingCoordinator

    @Inject
    lateinit var connectionRepository: ConnectionRepository

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var commandNotificationJob: Job? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())
        commandNotificationJob = serviceScope.launch {
            connectionRepository.commands.collect { command ->
                if (command.commandType == CommandType.START_BREATHING) {
                    showBreathingPrompt(command.commandId)
                }
            }
        }
        sensingCoordinator.start()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    override fun onDestroy() {
        commandNotificationJob?.cancel()
        serviceScope.cancel()
        sensingCoordinator.stop()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = getSystemService(NotificationManager::class.java)
        val channel = NotificationChannel(
            CHANNEL_ID,
            getString(R.string.sensing_notification_channel_name),
            NotificationManager.IMPORTANCE_LOW,
        )
        manager.createNotificationChannel(channel)
        val interventionChannel = NotificationChannel(
            INTERVENTION_CHANNEL_ID,
            "Cognitive Clone prompts",
            NotificationManager.IMPORTANCE_HIGH,
        ).apply {
            description = "Gentle, consent-first intervention prompts"
            enableVibration(true)
        }
        manager.createNotificationChannel(interventionChannel)
    }

    private fun buildNotification(): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle(getString(R.string.sensing_notification_title))
            .setContentText(getString(R.string.sensing_notification_text))
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .build()

    private fun showBreathingPrompt(commandId: String) {
        if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            return
        }

        val intent = MainActivity.breathingIntent(this, commandId)
        val pendingIntent = PendingIntent.getActivity(
            this,
            commandId.hashCode(),
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = NotificationCompat.Builder(this, INTERVENTION_CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentTitle("A calm reset is ready")
            .setContentText("Tap to start a 60-second guided breathing session.")
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_RECOMMENDATION)
            .setVibrate(longArrayOf(0L, 80L, 120L, 120L))
            .build()

        getSystemService(NotificationManager::class.java)
            .notify(BREATHING_PROMPT_NOTIFICATION_ID, notification)
    }

    companion object {
        private const val NOTIFICATION_ID = 1001
        private const val BREATHING_PROMPT_NOTIFICATION_ID = 1002
        private const val CHANNEL_ID = "cognitive_clone_sensing"
        private const val INTERVENTION_CHANNEL_ID = "cognitive_clone_interventions"

        fun start(context: Context) {
            ContextCompat.startForegroundService(context, Intent(context, SensingForegroundService::class.java))
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, SensingForegroundService::class.java))
        }
    }
}
