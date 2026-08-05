package com.cognitiveclone.phone.core.network

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

private val Context.connectionDataStore by preferencesDataStore(name = "connection_profile")

/**
 * DataStore-backed persistence for [ConnectionProfile] (Module: core/network)
 * and for the app's persistent [deviceId][getOrCreateDeviceId] (Module 1):
 * generated once with `UUID.randomUUID()` on first read and never
 * regenerated afterwards.
 */
@Singleton
class ConnectionProfileStore @Inject constructor(@ApplicationContext private val context: Context) {

    private object Keys {
        val HOST = stringPreferencesKey("host")
        val PORT = intPreferencesKey("port")
        val MODE = stringPreferencesKey("mode")
        val DEVICE_ID = stringPreferencesKey("device_id")
        val BLUETOOTH_ADDRESS = stringPreferencesKey("bluetooth_address")
    }

    val profile: Flow<ConnectionProfile> = context.connectionDataStore.data.map { prefs ->
        ConnectionProfile(
            host = prefs[Keys.HOST] ?: ConnectionProfile.DEFAULT_HOST,
            port = prefs[Keys.PORT] ?: ConnectionProfile.DEFAULT_PORT,
            mode = prefs[Keys.MODE]?.let { runCatching { ConnectionMode.valueOf(it) }.getOrNull() }
                ?: ConnectionMode.USB_ADB,
            bluetoothAddress = prefs[Keys.BLUETOOTH_ADDRESS],
        )
    }

    suspend fun updateHost(host: String) {
        context.connectionDataStore.edit { it[Keys.HOST] = host }
    }

    suspend fun updatePort(port: Int) {
        context.connectionDataStore.edit { it[Keys.PORT] = port }
    }

    suspend fun updateMode(mode: ConnectionMode) {
        context.connectionDataStore.edit { it[Keys.MODE] = mode.name }
    }

    /** Persists the MAC address of the laptop's Bluetooth adapter for BLUETOOTH mode. */
    suspend fun updateBluetoothAddress(address: String) {
        context.connectionDataStore.edit { it[Keys.BLUETOOTH_ADDRESS] = address }
    }

    val deviceId: Flow<String?> = context.connectionDataStore.data.map { it[Keys.DEVICE_ID] }

    /**
     * Returns the persistent device id, generating and persisting a new
     * random UUID the first time this is called on a fresh install. Every
     * subsequent call — across process restarts — returns the same value.
     */
    suspend fun getOrCreateDeviceId(): String {
        val existing = context.connectionDataStore.data.first()[Keys.DEVICE_ID]
        if (existing != null) return existing
        val generated = UUID.randomUUID().toString()
        context.connectionDataStore.edit { it[Keys.DEVICE_ID] = generated }
        return generated
    }
}
