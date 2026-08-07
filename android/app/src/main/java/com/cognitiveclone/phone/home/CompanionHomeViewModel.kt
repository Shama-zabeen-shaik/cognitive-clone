package com.cognitiveclone.phone.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.data.ConnectionRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import kotlin.math.roundToInt

data class CompanionHomeUiState(
    val cognitiveLoad: Int? = null,
    val stateLabel: String = "Getting oriented",
    val supportTitle: String = "Nori is getting the room ready",
    val supportMessage: String = "Live context will appear here as your devices reconnect.",
    val contributingFactors: List<String> = emptyList(),
    val connectedDevices: List<String> = emptyList(),
    val expectedDeviceCount: Int = 5,
    val phoneConnected: Boolean = false,
    val isRefreshing: Boolean = true,
    val lastUpdatedEpochMs: Long? = null,
)

@HiltViewModel
class CompanionHomeViewModel @Inject constructor(
    connectionRepository: ConnectionRepository,
    private val profileStore: ConnectionProfileStore,
) : ViewModel() {
    private val client = OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(4, TimeUnit.SECONDS)
        .build()

    private val _uiState = MutableStateFlow(CompanionHomeUiState())
    val uiState: StateFlow<CompanionHomeUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            connectionRepository.state.collectLatest { connection ->
                _uiState.update { it.copy(phoneConnected = connection.status == ConnectionStatus.CONNECTED) }
            }
        }
        viewModelScope.launch {
            profileStore.profile.collectLatest { profile ->
                val url = "${profile.restBaseUrl().trimEnd('/')}/api/v1/dashboard/current-state"
                while (isActive) {
                    refresh(url)
                    delay(REFRESH_INTERVAL_MS)
                }
            }
        }
    }

    private suspend fun refresh(url: String) {
        _uiState.update { it.copy(isRefreshing = it.cognitiveLoad == null) }
        val snapshot = withContext(Dispatchers.IO) {
            runCatching {
                client.newCall(Request.Builder().url(url).get().build()).execute().use { response ->
                    check(response.isSuccessful) { "Dashboard returned ${response.code}" }
                    parseSnapshot(JSONObject(response.body.string()))
                }
            }.getOrNull()
        }
        if (snapshot != null) {
            _uiState.update { current ->
                snapshot.copy(phoneConnected = current.phoneConnected, isRefreshing = false)
            }
        } else {
            _uiState.update { it.copy(isRefreshing = false) }
        }
    }

    private fun parseSnapshot(json: JSONObject): CompanionHomeUiState {
        val devices = json.optJSONArray("device_contributions")
        val connected = buildList {
            if (devices != null) {
                for (index in 0 until devices.length()) {
                    val device = devices.optJSONObject(index) ?: continue
                    if (device.optBoolean("connected")) add(device.optString("device_name", "Device"))
                }
            }
        }
        val factors = json.optJSONArray("top_contributing_factors")
        val factorLabels = buildList {
            if (factors != null) {
                for (index in 0 until minOf(3, factors.length())) {
                    factors.optJSONObject(index)?.optString("display_label")?.takeIf(String::isNotBlank)?.let(::add)
                }
            }
        }
        val support = json.optJSONObject("support_recommendation")
        return CompanionHomeUiState(
            cognitiveLoad = json.optDouble("cognitive_load").takeIf { !it.isNaN() }?.roundToInt(),
            stateLabel = json.optString("state_label", "steady").replaceFirstChar { it.uppercase() },
            supportTitle = support?.optString("title")?.takeIf(String::isNotBlank) ?: "No interruption needed",
            supportMessage = support?.optString("message")?.takeIf(String::isNotBlank)
                ?: "Nori is quietly keeping an eye on your context.",
            contributingFactors = factorLabels,
            connectedDevices = connected,
            expectedDeviceCount = devices?.length()?.coerceAtLeast(1) ?: 5,
            lastUpdatedEpochMs = System.currentTimeMillis(),
        )
    }

    override fun onCleared() {
        client.dispatcher.cancelAll()
        client.connectionPool.evictAll()
    }

    private companion object {
        const val REFRESH_INTERVAL_MS = 12_000L
    }
}
