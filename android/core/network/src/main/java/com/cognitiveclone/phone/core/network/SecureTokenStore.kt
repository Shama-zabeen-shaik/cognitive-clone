package com.cognitiveclone.phone.core.network

import android.content.Context
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Storage for exactly the two secrets this protocol carries — the pairing
 * token and the per-session token from `registration_ack` — per the spec's
 * security rule: never store either in plaintext SharedPreferences.
 */
interface SecureTokenStore {
    fun getPairingToken(): String?
    fun setPairingToken(token: String?)
    fun getSessionToken(): String?
    fun setSessionToken(token: String?)
    fun clear()
}

/** Real implementation, backed by [EncryptedSharedPreferences] (Keystore-derived key). */
@Singleton
class EncryptedPrefsTokenStore @Inject constructor(
    @ApplicationContext private val context: Context,
) : SecureTokenStore {

    private val prefs by lazy {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        EncryptedSharedPreferences.create(
            context,
            FILE_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        )
    }

    override fun getPairingToken(): String? = prefs.getString(KEY_PAIRING_TOKEN, null)

    override fun setPairingToken(token: String?) = prefs.edit {
        if (token == null) remove(KEY_PAIRING_TOKEN) else putString(KEY_PAIRING_TOKEN, token)
    }

    override fun getSessionToken(): String? = prefs.getString(KEY_SESSION_TOKEN, null)

    override fun setSessionToken(token: String?) = prefs.edit {
        if (token == null) remove(KEY_SESSION_TOKEN) else putString(KEY_SESSION_TOKEN, token)
    }

    override fun clear() = prefs.edit { clear() }

    private companion object {
        const val FILE_NAME = "cognitive_clone_secure_tokens"
        const val KEY_PAIRING_TOKEN = "pairing_token"
        const val KEY_SESSION_TOKEN = "session_token"
    }
}
