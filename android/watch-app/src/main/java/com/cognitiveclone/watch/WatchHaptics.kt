package com.cognitiveclone.watch

import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import org.json.JSONObject

class WatchHaptics(context: Context) {
    private val vibrator: Vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        context.getSystemService(VibratorManager::class.java).defaultVibrator
    } else {
        @Suppress("DEPRECATION")
        context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
    }
    private val handler = Handler(Looper.getMainLooper())
    private var completion: Runnable? = null

    fun play(command: JSONObject, onComplete: () -> Unit): Boolean {
        if (!vibrator.hasVibrator()) return false
        cancel()

        val intensity = command.optDouble("intensity", 0.5).coerceIn(0.1, 1.0)
        val amplitude = (255 * intensity).toInt().coerceIn(1, 255)
        val type = command.optString("interventionType")
        val (timings, amplitudes) = when (type) {
            "GUIDED_BREATHING", "MANUAL_RECOVERY", "BOX_BREATHING" -> breathingWaveform(command, amplitude)
            "MOVEMENT_RESET" -> longArrayOf(120, 180, 120, 1_200, 220) to intArrayOf(amplitude, 0, amplitude, 0, amplitude / 2)
            "GROUNDING_RESET" -> longArrayOf(180, 700, 180, 700, 180) to intArrayOf(amplitude / 2, 0, amplitude / 2, 0, amplitude / 2)
            "RECOVERY_COMPLETE" -> longArrayOf(100, 120, 240) to intArrayOf(amplitude / 2, 0, amplitude)
            else -> longArrayOf(180) to intArrayOf(amplitude)
        }
        vibrator.vibrate(VibrationEffect.createWaveform(timings, amplitudes, -1))
        val duration = timings.sum().coerceAtMost(command.optLong("durationSeconds", 120) * 1_000L)
        completion = Runnable {
            completion = null
            onComplete()
        }.also { handler.postDelayed(it, duration) }
        return true
    }

    fun cancel() {
        completion?.let(handler::removeCallbacks)
        completion = null
        vibrator.cancel()
    }

    private fun breathingWaveform(command: JSONObject, amplitude: Int): Pair<LongArray, IntArray> {
        val pattern = command.optJSONObject("breathingPattern")
        val inhaleMs = ((pattern?.optDouble("inhaleSeconds", 4.0) ?: 4.0) * 1_000).toLong()
        val holdMs = ((pattern?.optDouble("holdSeconds", 0.0) ?: 0.0) * 1_000).toLong()
        val exhaleMs = ((pattern?.optDouble("exhaleSeconds", 6.0) ?: 6.0) * 1_000).toLong()
        val restMs = ((pattern?.optDouble("restSeconds", 1.0) ?: 1.0) * 1_000).toLong()
        val cycles = (pattern?.optInt("cycles", 4) ?: 4).coerceIn(1, 12)
        val times = mutableListOf<Long>()
        val amps = mutableListOf<Int>()
        repeat(cycles) {
            times += 180L; amps += (amplitude * 0.6).toInt()
            times += (inhaleMs - 180L).coerceAtLeast(0L); amps += 0
            if (holdMs > 0) { times += holdMs; amps += (amplitude * 0.25).toInt() }
            times += 420L; amps += amplitude
            times += (exhaleMs - 420L).coerceAtLeast(0L); amps += 0
            if (restMs > 0) { times += restMs; amps += 0 }
        }
        return times.toLongArray() to amps.toIntArray()
    }
}
