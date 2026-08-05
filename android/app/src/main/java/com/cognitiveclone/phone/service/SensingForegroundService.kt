package com.cognitiveclone.phone.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.R
import com.cognitiveclone.phone.sensing.SensingCoordinator
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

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

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())
        sensingCoordinator.start()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    override fun onDestroy() {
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
    }

    private fun buildNotification(): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle(getString(R.string.sensing_notification_title))
            .setContentText(getString(R.string.sensing_notification_text))
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .build()

    companion object {
        private const val NOTIFICATION_ID = 1001
        private const val CHANNEL_ID = "cognitive_clone_sensing"

        fun start(context: Context) {
            ContextCompat.startForegroundService(context, Intent(context, SensingForegroundService::class.java))
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, SensingForegroundService::class.java))
        }
    }
}
