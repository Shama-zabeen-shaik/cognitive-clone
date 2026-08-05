package com.cognitiveclone.phone.core.model.domain

/** Module 5 — coarse load bucket derived from [NotificationLoadSummary.burstScore]/rate. */
enum class NotificationLoadLevel {
    LOW,
    MODERATE,
    HIGH,
    OVERLOAD,
}

/**
 * Rolling-window notification-load summary (Module 5), built from
 * `NotificationListenerService` (requires Notification Access --
 * `CapabilityNames.NOTIFICATION_ACCESS`). Metadata only -- counts, rates,
 * and category labels. Title/body/sender/message content is never read
 * out of the posted notifications this summary is derived from.
 */
data class NotificationLoadSummary(
    val windowStartEpochMs: Long,
    val windowEndEpochMs: Long,
    val postedCount: Int,
    val removedCount: Int,
    val ratePerMinute: Double,
    val burstScore: Double,
    val loadLevel: NotificationLoadLevel,
    val categoryCounts: Map<String, Int>,
    val approximateDismissalRate: Double?,
    val averageTimeToRemovalMs: Long?,
)
