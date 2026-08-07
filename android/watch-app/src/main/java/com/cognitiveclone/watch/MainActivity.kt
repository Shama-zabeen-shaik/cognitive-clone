package com.cognitiveclone.watch

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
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
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class MainActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var connection: TextView
    private lateinit var heartRate: TextView
    private lateinit var temperature: TextView
    private lateinit var sensingToggle: Button
    private lateinit var endpoint: EditText
    private lateinit var servicePanel: LinearLayout
    private lateinit var mainScreen: ScrollView
    private lateinit var interventionScreen: LinearLayout
    private lateinit var breathInstruction: TextView
    private lateinit var breathTimer: TextView
    private var currentState = "STARTING"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(buildContent())
        requestRuntimePermissions()
        handler.post(refreshLoop)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun buildContent(): View {
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(38, 34, 38, 30)
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(5, 9, 14), Color.rgb(8, 25, 27), Color.rgb(5, 9, 14)),
            )
        }

        val brand = label("SEVENTH SENSE", 9f, MINT, true).apply {
            letterSpacing = 0.16f
            contentDescription = "Seventh Sense. Long press for service settings."
            setOnLongClickListener {
                servicePanel.visibility = if (servicePanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
                true
            }
        }
        content.addView(brand)

        connection = pill("STARTING").apply {
            contentDescription = "Connection status"
            setOnClickListener {
                if (currentState != "LIVE") saveAndStart()
            }
        }
        content.addView(connection.withMargins(0, 8, 0, 22))

        heartRate = label("—", 36f, Color.WHITE, true)
        content.addView(heartRate)
        content.addView(label("HEART RATE", 9f, MUTED, true).apply { letterSpacing = 0.12f })

        content.addView(View(this).apply {
            background = rounded(Color.rgb(49, 78, 77), 1f)
        }, LinearLayout.LayoutParams(96, 1).apply { setMargins(0, 18, 0, 18) })

        temperature = label("—", 25f, Color.rgb(226, 236, 236), true)
        content.addView(temperature)
        content.addView(label("WRIST TEMPERATURE", 9f, MUTED, true).apply { letterSpacing = 0.1f })

        val breathe = Button(this).apply {
            text = "BREATHE"
            contentDescription = "Start guided breathing"
            setTextColor(Color.rgb(4, 20, 18))
            textSize = 10f
            typeface = Typeface.DEFAULT_BOLD
            background = rounded(MINT, 22f)
            setOnClickListener {
                ContextCompat.startForegroundService(
                    this@MainActivity,
                    Intent(this@MainActivity, WatchSensingService::class.java).apply {
                        action = WatchSensingService.ACTION_START_BREATHING
                    },
                )
            }
        }
        sensingToggle = Button(this).apply {
            text = "PAUSE"
            contentDescription = "Pause sensing"
            setTextColor(Color.rgb(192, 210, 209))
            textSize = 10f
            typeface = Typeface.DEFAULT_BOLD
            isAllCaps = true
            background = rounded(Color.argb(90, 16, 35, 38), 22f, Color.rgb(49, 78, 77))
            setOnClickListener { toggleSensing() }
        }
        content.addView(LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            addView(breathe, LinearLayout.LayoutParams(128, 46).apply { setMargins(0, 0, 6, 0) })
            addView(sensingToggle, LinearLayout.LayoutParams(90, 46).apply { setMargins(6, 0, 0, 0) })
        }.withMargins(0, 16, 0, 8))

        content.addView(label("PRIVATE  •  ON-DEVICE", 8f, Color.rgb(102, 128, 130), true).apply {
            letterSpacing = 0.12f
        })

        servicePanel = buildServicePanel().apply { visibility = View.GONE }
        content.addView(servicePanel)

        mainScreen = ScrollView(this).apply {
            isFillViewport = true
            overScrollMode = View.OVER_SCROLL_NEVER
            addView(content)
        }
        interventionScreen = buildInterventionScreen().apply { visibility = View.GONE }
        return FrameLayout(this).apply {
            addView(mainScreen, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            addView(interventionScreen, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
    }

    private fun buildInterventionScreen() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(42, 34, 42, 28)
        background = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(Color.rgb(4, 11, 15), Color.rgb(9, 35, 34), Color.rgb(4, 11, 15)),
        )
        addView(label("SEVENTH SENSE", 9f, MINT, true).apply { letterSpacing = 0.16f })
        breathInstruction = label("INHALE", 25f, Color.WHITE, true)
        addView(FrameLayout(this@MainActivity).apply {
            background = rounded(Color.argb(70, 44, 104, 94), 100f, MINT)
            addView(breathInstruction, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }, LinearLayout.LayoutParams(176, 176).apply { setMargins(0, 18, 0, 12) })
        breathTimer = label("1:00", 14f, Color.rgb(190, 211, 209), true)
        addView(breathTimer)
        addView(Button(this@MainActivity).apply {
            text = "STOP"
            contentDescription = "Stop guided breathing"
            setTextColor(Color.WHITE)
            textSize = 11f
            typeface = Typeface.DEFAULT_BOLD
            background = rounded(Color.rgb(68, 39, 44), 24f, Color.rgb(151, 81, 91))
            setOnClickListener {
                ContextCompat.startForegroundService(
                    this@MainActivity,
                    Intent(this@MainActivity, WatchSensingService::class.java).apply {
                        action = WatchSensingService.ACTION_CANCEL_INTERVENTION
                    },
                )
            }
        }, LinearLayout.LayoutParams(150, 48).apply { setMargins(0, 16, 0, 0) })
    }

    private fun buildServicePanel() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(0, 18, 0, 0)

        endpoint = EditText(this@MainActivity).apply {
            setText(WatchEndpointStore(this@MainActivity).primaryEndpoint())
            setTextColor(Color.WHITE)
            textSize = 10f
            isSingleLine = true
            background = rounded(Color.rgb(18, 34, 38), 18f)
            setPadding(16, 8, 16, 8)
            contentDescription = "Backend service endpoint"
        }
        addView(endpoint, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 52))
        addView(Button(this@MainActivity).apply {
            text = "RECONNECT"
            setTextColor(Color.rgb(4, 20, 18))
            textSize = 10f
            typeface = Typeface.DEFAULT_BOLD
            background = rounded(MINT, 22f)
            setOnClickListener { saveAndStart() }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 48).apply {
            setMargins(0, 8, 0, 0)
        })
    }

    private fun saveAndStart() {
        if (!WatchEndpointStore(this).save(endpoint.text.toString())) {
            endpoint.error = "Invalid service address"
            return
        }
        ContextCompat.startForegroundService(this, Intent(this, WatchSensingService::class.java))
        servicePanel.visibility = View.GONE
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
            if (interventionActive) {
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            } else {
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            }
            mainScreen.visibility = if (interventionActive) View.GONE else View.VISIBLE
            interventionScreen.visibility = if (interventionActive) View.VISIBLE else View.GONE
            if (interventionActive) updateBreathingGuide(values)
            currentState = values.getString(WatchSensingService.KEY_CONNECTION, "STARTING") ?: "STARTING"
            connection.text = when (currentState) {
                "LIVE" -> "●  LIVE"
                "PAUSED" -> "PAUSED"
                "OFFLINE", "REJECTED" -> "TAP TO RETRY"
                else -> "CONNECTING"
            }
            connection.setTextColor(if (currentState == "LIVE") MINT else AMBER)
            heartRate.text = cleanMetric(values.getString(WatchSensingService.KEY_HEART_RATE, null), "bpm")
            temperature.text = cleanMetric(values.getString(WatchSensingService.KEY_TEMPERATURE, null), "wrist")
            sensingToggle.text = if (currentState in setOf("PAUSED", "OFFLINE", "REJECTED")) "START" else "PAUSE"
            sensingToggle.contentDescription = if (sensingToggle.text == "START") "Start sensing" else "Pause sensing"
            handler.postDelayed(this, 1_000)
        }
    }

    private fun updateBreathingGuide(values: android.content.SharedPreferences) {
        val now = System.currentTimeMillis()
        val startedAt = values.getLong(WatchSensingService.KEY_INTERVENTION_STARTED_AT, now)
        val endsAt = values.getLong(WatchSensingService.KEY_INTERVENTION_ENDS_AT, now)
        val cyclePosition = ((now - startedAt).coerceAtLeast(0L) % 11_000L)
        breathInstruction.text = when {
            cyclePosition < 4_000L -> "INHALE"
            cyclePosition < 10_000L -> "EXHALE"
            else -> "REST"
        }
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

    private fun pill(value: String) = label(value, 10f, AMBER, true).apply {
        background = rounded(Color.argb(110, 17, 39, 41), 24f, Color.rgb(48, 84, 82))
        setPadding(18, 7, 18, 7)
    }

    private fun label(value: String, size: Float, color: Int, bold: Boolean) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        gravity = Gravity.CENTER
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun rounded(fill: Int, radius: Float, stroke: Int? = null) = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = radius
        stroke?.let { setStroke(1, it) }
    }

    private fun <T : View> T.withMargins(left: Int, top: Int, right: Int, bottom: Int): T {
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            setMargins(left, top, right, bottom)
        }
        return this
    }

    companion object {
        private val MINT = Color.rgb(142, 240, 209)
        private val AMBER = Color.rgb(244, 199, 116)
        private val MUTED = Color.rgb(146, 166, 170)
    }
}
