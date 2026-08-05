package com.cognitiveclone.phone.feature.onboarding

import android.content.Context
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.domain.RegisterDevice
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** UI state for the onboarding/consent screen. */
data class OnboardingUiState(
    val consent: Map<String, Boolean> = ConsentSignals.ALL.associateWith { ConsentSignals.defaultFor(it) },
    val isSubmitting: Boolean = false,
    val errorMessage: String? = null,
)

/**
 * Backs the onboarding/consent screen: exposes the current [ConsentStore]
 * snapshot, lets the user flip individual toggles, and — on "Continue" —
 * calls [RegisterDevice].
 */
@HiltViewModel
class OnboardingViewModel @Inject constructor(
    private val consentStore: ConsentStore,
    private val registerDevice: RegisterDevice,
    @ApplicationContext private val context: Context,
) : ViewModel() {

    private val _isSubmitting = MutableStateFlow(false)
    private val _errorMessage = MutableStateFlow<String?>(null)

    val uiState: StateFlow<OnboardingUiState> = kotlinx.coroutines.flow.combine(
        consentStore.consent,
        _isSubmitting,
        _errorMessage,
    ) { consent, submitting, error ->
        OnboardingUiState(consent = consent, isSubmitting = submitting, errorMessage = error)
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = OnboardingUiState(),
    )

    fun setConsent(signalName: String, enabled: Boolean) {
        viewModelScope.launch { consentStore.setEnabled(signalName, enabled) }
    }

    /**
     * Registers this device via [RegisterDevice] and, on success, invokes
     * [onSuccess] (the caller's `onOnboardingComplete` navigation hook). On
     * failure, surfaces the error via [OnboardingUiState.errorMessage]
     * instead of navigating.
     */
    fun completeOnboarding(onSuccess: () -> Unit) {
        viewModelScope.launch {
            _isSubmitting.value = true
            _errorMessage.value = null
            when (val result = registerDevice(appVersion())) {
                is AppResult.Success -> {
                    _isSubmitting.value = false
                    onSuccess()
                }
                is AppResult.Failure -> {
                    _isSubmitting.value = false
                    _errorMessage.value = result.error.message
                }
            }
        }
    }

    private fun appVersion(): String = try {
        @Suppress("DEPRECATION")
        context.packageManager.getPackageInfo(context.packageName, 0).versionName ?: "unknown"
    } catch (e: Exception) {
        "unknown"
    }
}
