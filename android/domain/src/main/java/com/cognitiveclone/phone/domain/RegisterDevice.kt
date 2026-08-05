package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.protocol.ProtocolCapability
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.data.ConnectionRepository
import javax.inject.Inject

/**
 * Module 1 entry point: builds this device's capability snapshot, fetches a
 * pairing token, and opens the WebSocket session — i.e. everything between
 * "user taps connect" and the server accepting `registration_ack`.
 */
class RegisterDevice @Inject constructor(
    private val connectionRepository: ConnectionRepository,
    private val capabilityManager: CapabilityManager,
) {
    suspend operator fun invoke(appVersion: String): AppResult<Unit> {
        val capabilities = capabilityManager.capabilities.value.map { (name, state) ->
            ProtocolCapability(name = name, state = state)
        }
        return connectionRepository.registerAndConnect(appVersion, capabilities)
    }
}
