package com.cognitiveclone.phone.core.sensing.environment.notifications

import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import com.cognitiveclone.phone.core.model.domain.AppCategory

/**
 * Module 5 helper. Classifies a notification's source app the same way
 * Module 4 (app usage) buckets apps -- via the app's own declared
 * `android:appCategory` manifest attribute, surfaced as
 * [ApplicationInfo.category] -- rather than any per-notification
 * `Notification.category` field, which is frequently left unset by apps.
 * Reads only the source package name; never touches notification content.
 */
object NotificationAppCategoryClassifier {

    fun classify(context: Context, packageName: String): AppCategory {
        val androidCategory = try {
            context.packageManager.getApplicationInfo(packageName, 0).category
        } catch (e: PackageManager.NameNotFoundException) {
            ApplicationInfo.CATEGORY_UNDEFINED
        }
        return mapAndroidCategory(androidCategory)
    }

    private fun mapAndroidCategory(androidCategory: Int): AppCategory = when (androidCategory) {
        ApplicationInfo.CATEGORY_GAME,
        ApplicationInfo.CATEGORY_AUDIO,
        ApplicationInfo.CATEGORY_VIDEO,
        -> AppCategory.ENTERTAINMENT

        ApplicationInfo.CATEGORY_SOCIAL -> AppCategory.SOCIAL
        ApplicationInfo.CATEGORY_PRODUCTIVITY -> AppCategory.PRODUCTIVITY
        // Android's own app-category taxonomy has no direct "communication" bucket (email/chat
        // apps mostly report CATEGORY_UNDEFINED or CATEGORY_SOCIAL); everything else -- news,
        // maps, images, accessibility, undefined -- falls back to OTHER.
        else -> AppCategory.OTHER
    }
}
