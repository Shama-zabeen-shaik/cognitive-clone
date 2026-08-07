package com.cognitiveclone.watch

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import java.util.EnumMap

class MainActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var connection: TextView
    private lateinit var heartRate: TextView
    private lateinit var temperature: TextView
    private lateinit var sensingToggle: TextView
    private lateinit var endpoint: EditText
    private lateinit var servicePanel: LinearLayout
    private lateinit var experiencePanel: LinearLayout
    private lateinit var mainScreen: View
    private lateinit var interventionScreen: LinearLayout
    private lateinit var breathInstruction: TextView
    private lateinit var breathTimer: TextView
    private lateinit var breathProgress: TextView
    private lateinit var homeNori: ImageView
    private lateinit var breathingNori: ImageView
    private lateinit var noriMessage: TextView
    private var currentState = "STARTING"
    private var currentHomeExpression: NoriExpression? = null

    private val sprite by lazy { BitmapFactory.decodeResource(resources, R.drawable.nori_desktop_sprite) }
    private val noriFrames = EnumMap<NoriExpression, Bitmap>(NoriExpression::class.java)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(buildContent())
        requestRuntimePermissions()
        handler.post(refreshLoop)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        noriFrames.values.forEach { if (!it.isRecycled) it.recycle() }
        super.onDestroy()
    }

    private fun buildContent(): View {
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(14), dp(5), dp(14), dp(5))
            setBackgroundColor(CREAM)
        }

        connection = label("SEVENTH SENSE · CONNECTING", 7f, FOREST, true).apply {
            letterSpacing = .1f
            contentDescription = "Seventh Sense connection status. Long press for service settings."
            setOnLongClickListener {
                val showingSettings = servicePanel.visibility != View.VISIBLE
                servicePanel.visibility = if (showingSettings) View.VISIBLE else View.GONE
                experiencePanel.visibility = if (showingSettings) View.GONE else View.VISIBLE
                true
            }
            setOnClickListener { if (currentState != "LIVE") saveAndStart() }
        }
        content.addView(connection, wrapContent().apply { setMargins(0, 0, 0, dp(1)) })

        experiencePanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
        }

        homeNori = noriView("Nori looks calm")
        setNoriFrame(homeNori, NoriExpression.CALM)
        experiencePanel.addView(homeNori, LinearLayout.LayoutParams(dp(80), dp(80)))

        noriMessage = displayLabel("I’m getting oriented.", 10f, INK).apply {
            gravity = Gravity.CENTER
            maxLines = 1
        }
        experiencePanel.addView(noriMessage, matchWidth())

        val metrics = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
        }
        heartRate = displayLabel("—", 13f, FOREST)
        val heartCard = metricPill(heartRate, "HEART · BPM")
        temperature = displayLabel("—", 13f, FOREST)
        val temperatureCard = metricPill(temperature, "WRIST · °C")
        metrics.addView(heartCard, LinearLayout.LayoutParams(dp(72), dp(34)).apply { setMargins(0, 0, dp(3), 0) })
        metrics.addView(temperatureCard, LinearLayout.LayoutParams(dp(72), dp(34)).apply { setMargins(dp(3), 0, 0, 0) })
        experiencePanel.addView(metrics, matchWidth().apply { setMargins(0, dp(3), 0, dp(4)) })

        val breathe = Button(this).apply {
            text = "BREATHE WITH NORI"
            contentDescription = "Start guided breathing with Nori"
            setTextColor(Color.WHITE)
            textSize = 7.5f
            typeface = Typeface.DEFAULT_BOLD
            isAllCaps = false
            background = rounded(FOREST, 18f)
            setOnClickListener {
                ContextCompat.startForegroundService(
                    this@MainActivity,
                    Intent(this@MainActivity, WatchSensingService::class.java).apply {
                        action = WatchSensingService.ACTION_START_BREATHING
                    },
                )
            }
        }
        sensingToggle = label("Pause sensing", 7f, FOREST, true).apply {
            contentDescription = "Pause sensing"
            setOnClickListener { toggleSensing() }
        }
        experiencePanel.addView(breathe, LinearLayout.LayoutParams(dp(132), dp(34)))
        experiencePanel.addView(sensingToggle, LinearLayout.LayoutParams(dp(92), dp(20)))
        content.addView(experiencePanel, matchWidth())

        servicePanel = buildServicePanel().apply { visibility = View.GONE }
        content.addView(servicePanel, matchWidth().apply { setMargins(dp(12), dp(8), dp(12), 0) })

        mainScreen = content
        interventionScreen = buildInterventionScreen().apply { visibility = View.GONE }
        return FrameLayout(this).apply {
            setBackgroundColor(CREAM)
            addView(mainScreen, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            addView(interventionScreen, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
    }

    private fun buildInterventionScreen() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setPadding(dp(16), dp(8), dp(16), dp(8))
        setBackgroundColor(CREAM)
        addView(label("A QUIET RESET", 7f, FOREST, true).apply { letterSpacing = .16f })
        breathingNori = noriView("Nori is breathing with you")
        setNoriFrame(breathingNori, NoriExpression.RELIEVED)
        addView(breathingNori, LinearLayout.LayoutParams(dp(70), dp(70)))
        breathInstruction = displayLabel("INHALE", 20f, INK)
        addView(breathInstruction)
        breathProgress = label("Cycle 1 of 5", 8f, INK_MUTED, false)
        addView(breathProgress)
        breathTimer = displayLabel("1:00", 12f, TERRACOTTA)
        addView(breathTimer, wrapContent().apply { setMargins(0, dp(2), 0, 0) })
        addView(Button(this@MainActivity).apply {
            text = "END SESSION"
            contentDescription = "Stop guided breathing"
            setTextColor(FOREST)
            textSize = 7.5f
            typeface = Typeface.DEFAULT_BOLD
            isAllCaps = false
            background = rounded(Color.WHITE, 23f, OUTLINE)
            setOnClickListener {
                ContextCompat.startForegroundService(
                    this@MainActivity,
                    Intent(this@MainActivity, WatchSensingService::class.java).apply {
                        action = WatchSensingService.ACTION_CANCEL_INTERVENTION
                    },
                )
            }
        }, LinearLayout.LayoutParams(dp(104), dp(30)).apply { setMargins(0, dp(4), 0, 0) })
    }

    private fun buildServicePanel() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(0, dp(16), 0, 0)
        endpoint = EditText(this@MainActivity).apply {
            setText(WatchEndpointStore(this@MainActivity).primaryEndpoint())
            setTextColor(INK)
            textSize = 9f
            isSingleLine = true
            background = rounded(Color.WHITE, 18f, OUTLINE)
            setPadding(dp(14), dp(7), dp(14), dp(7))
            contentDescription = "Backend service endpoint"
        }
        addView(endpoint, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)))
        addView(Button(this@MainActivity).apply {
            text = "Reconnect"
            setTextColor(Color.WHITE)
            textSize = 9f
            typeface = Typeface.DEFAULT_BOLD
            isAllCaps = false
            background = rounded(FOREST, 22f)
            setOnClickListener { saveAndStart() }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(46)).apply { setMargins(0, dp(7), 0, 0) })
    }

    private fun saveAndStart() {
        if (!WatchEndpointStore(this).save(endpoint.text.toString())) {
            endpoint.error = "Invalid service address"
            return
        }
        ContextCompat.startForegroundService(this, Intent(this, WatchSensingService::class.java))
        servicePanel.visibility = View.GONE
        experiencePanel.visibility = View.VISIBLE
    }

    private fun toggleSensing() {
        if (currentState in setOf("LIVE", "CONNECTING", "REGISTERING", "STARTING")) {
            stopService(Intent(this, WatchSensingService::class.java))
            getSharedPreferences(WatchSensingService.STATUS_PREFERENCES, MODE_PRIVATE)
                .edit().putString(WatchSensingService.KEY_CONNECTION, "PAUSED").apply()
        } else {
            saveAndStart()
        }
    }

    private val refreshLoop = object : Runnable {
        override fun run() {
            val values = getSharedPreferences(WatchSensingService.STATUS_PREFERENCES, MODE_PRIVATE)
            val interventionActive = values.getBoolean(WatchSensingService.KEY_INTERVENTION_ACTIVE, false)
            if (interventionActive) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            mainScreen.visibility = if (interventionActive) View.GONE else View.VISIBLE
            interventionScreen.visibility = if (interventionActive) View.VISIBLE else View.GONE
            if (interventionActive) updateBreathingGuide(values)

            currentState = values.getString(WatchSensingService.KEY_CONNECTION, "STARTING") ?: "STARTING"
            connection.text = when (currentState) {
                "LIVE" -> "SEVENTH SENSE · ● LIVE"
                "PAUSED" -> "SEVENTH SENSE · PAUSED"
                "OFFLINE", "REJECTED" -> "SEVENTH SENSE · TAP TO RETRY"
                else -> "SEVENTH SENSE · CONNECTING"
            }
            connection.setTextColor(if (currentState == "LIVE") FOREST else TERRACOTTA)
            heartRate.text = cleanMetric(values.getString(WatchSensingService.KEY_HEART_RATE, null), "bpm")
            temperature.text = cleanMetric(values.getString(WatchSensingService.KEY_TEMPERATURE, null), "wrist")
            sensingToggle.text = if (currentState in setOf("PAUSED", "OFFLINE", "REJECTED")) "Start sensing" else "Pause sensing"
            sensingToggle.contentDescription = sensingToggle.text

            val expression = when (currentState) {
                "LIVE" -> NoriExpression.CALM
                "OFFLINE", "REJECTED" -> NoriExpression.CONCERNED
                else -> NoriExpression.ATTENTIVE
            }
            if (currentHomeExpression != expression) {
                currentHomeExpression = expression
                setNoriFrame(homeNori, expression)
            }
            noriMessage.text = when (currentState) {
                "LIVE" -> "Your signals are in sync."
                "PAUSED" -> "I’ll be here when you’re ready."
                "OFFLINE", "REJECTED" -> "Let’s reconnect the room."
                else -> "I’m getting oriented."
            }
            handler.postDelayed(this, 1_000)
        }
    }

    private fun updateBreathingGuide(values: android.content.SharedPreferences) {
        val now = System.currentTimeMillis()
        val startedAt = values.getLong(WatchSensingService.KEY_INTERVENTION_STARTED_AT, now)
        val endsAt = values.getLong(WatchSensingService.KEY_INTERVENTION_ENDS_AT, now)
        val elapsed = (now - startedAt).coerceAtLeast(0L)
        val cyclePosition = elapsed % 12_000L
        val scale = when {
            cyclePosition < 4_000L -> 1f + .08f * (cyclePosition / 4_000f)
            cyclePosition < 8_000L -> 1.08f
            else -> 1.08f - .1f * ((cyclePosition - 8_000L) / 4_000f)
        }
        breathingNori.scaleX = scale
        breathingNori.scaleY = scale
        breathInstruction.text = when {
            cyclePosition < 4_000L -> "INHALE"
            cyclePosition < 8_000L -> "HOLD"
            else -> "EXHALE"
        }
        val totalCycles = (((endsAt - startedAt).coerceAtLeast(12_000L)) / 12_000L).toInt().coerceIn(4, 5)
        val cycle = ((elapsed / 12_000L).toInt() + 1).coerceAtMost(totalCycles)
        breathProgress.text = "Cycle $cycle of $totalCycles"
        val seconds = ((endsAt - now).coerceAtLeast(0L) + 999L) / 1_000L
        breathTimer.text = "%d:%02d".format(seconds / 60L, seconds % 60L)
    }

    private fun cleanMetric(raw: String?, trailingWord: String): String =
        raw?.replace(" $trailingWord", "")?.takeUnless { it.startsWith("Awaiting") } ?: "—"

    private fun requestRuntimePermissions() {
        val permissions = buildList {
            add(Manifest.permission.ACTIVITY_RECOGNITION)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
            if (Build.VERSION.SDK_INT >= 36) {
                add("android.permission.health.READ_HEART_RATE")
                add("android.permission.health.READ_SKIN_TEMPERATURE")
            } else {
                add(Manifest.permission.BODY_SENSORS)
            }
        }.filter { ActivityCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }
        if (permissions.isEmpty()) saveAndStart() else ActivityCompat.requestPermissions(this, permissions.toTypedArray(), 41)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, results)
        if (requestCode == 41 && results.all { it == PackageManager.PERMISSION_GRANTED }) saveAndStart()
    }

    private fun noriView(description: String) = ImageView(this).apply {
        scaleType = ImageView.ScaleType.FIT_CENTER
        contentDescription = description
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
    }

    private fun metricPill(value: TextView, caption: String) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = rounded(Color.WHITE, 15f, OUTLINE)
        addView(value)
        addView(label(caption, 5.5f, INK_MUTED, true).apply { letterSpacing = .06f })
    }

    private fun setNoriFrame(view: ImageView, expression: NoriExpression) {
        val frame = noriFrames.getOrPut(expression) {
            val halfWidth = sprite.width / 2
            val halfHeight = sprite.height / 2
            val x = if (expression in setOf(NoriExpression.ATTENTIVE, NoriExpression.RELIEVED)) halfWidth else 0
            val y = if (expression in setOf(NoriExpression.CONCERNED, NoriExpression.RELIEVED)) halfHeight else 0
            Bitmap.createBitmap(sprite, x, y, halfWidth, halfHeight)
        }
        view.setImageBitmap(frame)
        view.contentDescription = when (expression) {
            NoriExpression.CALM -> "Nori looks calm"
            NoriExpression.ATTENTIVE -> "Nori is attentive"
            NoriExpression.CONCERNED -> "Nori looks gently concerned"
            NoriExpression.RELIEVED -> "Nori looks relieved"
        }
    }

    private fun pill(value: String) = label(value, 8f, TERRACOTTA, true).apply {
        background = rounded(Color.WHITE, 22f, OUTLINE)
        setPadding(dp(10), dp(6), dp(10), dp(6))
    }

    private fun label(value: String, size: Float, color: Int, bold: Boolean) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        gravity = Gravity.CENTER
        typeface = if (bold) Typeface.DEFAULT_BOLD else Typeface.DEFAULT
    }

    private fun displayLabel(value: String, size: Float, color: Int) = label(value, size, color, false).apply {
        typeface = Typeface.create(Typeface.SERIF, Typeface.NORMAL)
    }

    private fun rounded(fill: Int, radiusDp: Float, stroke: Int? = null) = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = dp(radiusDp)
        stroke?.let { setStroke(dp(1), it) }
    }

    private fun matchWidth() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
    private fun wrapContent() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT)
    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
    private fun dp(value: Float): Float = value * resources.displayMetrics.density

    private enum class NoriExpression { CALM, ATTENTIVE, CONCERNED, RELIEVED }

    companion object {
        private val CREAM = Color.rgb(246, 243, 236)
        private val FOREST = Color.rgb(53, 105, 92)
        private val FOREST_DARK = Color.rgb(32, 83, 69)
        private val INK = Color.rgb(23, 34, 30)
        private val INK_MUTED = Color.rgb(82, 96, 90)
        private val TERRACOTTA = Color.rgb(181, 107, 67)
        private val SOFT_GOLD = Color.rgb(216, 182, 119)
        private val MINT_FADE = Color.rgb(186, 211, 201)
        private val OUTLINE = Color.rgb(205, 211, 202)
    }
}
