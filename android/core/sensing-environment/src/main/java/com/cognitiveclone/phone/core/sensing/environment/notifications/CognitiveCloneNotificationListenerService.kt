package com.cognitiveclone.phone.core.sensing.environment.notifications

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

/**
 * Module 5 real signal source. The system instantiates and owns this
 * Service's lifecycle -- Hilt cannot construct it, so it uses
 * `@AndroidEntryPoint` field injection instead of a constructor.
 *
 * Reads only: the source package name (for category counting, see
 * [NotificationAppCategoryClassifier]), post/removal timestamps, the
 * system-assigned notification key (used solely to correlate a posted
 * event with its later removal so time-to-removal can be computed -- it
 * carries no user content), and the [NotificationListenerService] removal
 * reason. Title, text, sender, and every other `Notification.EXTRA_*`
 * field is never read.
 */
@AndroidEntryPoint
class CognitiveCloneNotificationListenerService : NotificationListenerService() {

    @Inject
    lateinit var aggregator: NotificationEventAggregator

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        aggregator.onNotificationPosted(
            id = sbn.key,
            packageName = sbn.packageName,
            category = NotificationAppCategoryClassifier.classify(applicationContext, sbn.packageName),
            postedAtEpochMs = System.currentTimeMillis(),
        )
    }

    override fun onNotificationRemoved(
        sbn: StatusBarNotification,
        rankingMap: RankingMap,
        reason: Int,
    ) {
        aggregator.onNotificationRemoved(
            id = sbn.key,
            packageName = sbn.packageName,
            category = NotificationAppCategoryClassifier.classify(applicationContext, sbn.packageName),
            removedAtEpochMs = System.currentTimeMillis(),
            reason = reason,
        )
    }
}
