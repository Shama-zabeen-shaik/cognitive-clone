package com.cognitiveclone.phone.core.model.domain

/** Module 4 — broad category buckets; package-level detail is opt-in only (see [AppUsageSummary.topPackages]). */
enum class AppCategory {
    PRODUCTIVITY,
    COMMUNICATION,
    SOCIAL,
    ENTERTAINMENT,
    OTHER,
}

/**
 * Rolling-window app-usage summary (Module 4), built from
 * `UsageStatsManager` (requires Usage Access, granted via Settings --
 * `CapabilityNames.USAGE_ACCESS`). Metadata only: durations and category
 * buckets, never screen contents.
 *
 * [topPackages] is empty unless the user has explicitly enabled the
 * development "package-level diagnostics" setting (off by default, and
 * itself explicitly marked less private in the Settings screen) --
 * package-name reporting is opt-in, everything else here is on by default.
 */
data class AppUsageSummary(
    val windowStartEpochMs: Long,
    val windowEndEpochMs: Long,
    val foregroundDurationMs: Long,
    val foregroundTransitionCount: Int,
    val distinctAppCount: Int,
    val rapidSwitchingRatePerMinute: Double,
    val dominantCategory: AppCategory,
    val productivityDurationMs: Long,
    val communicationDurationMs: Long,
    val socialDurationMs: Long,
    val entertainmentDurationMs: Long,
    val otherDurationMs: Long,
    val topPackages: List<String> = emptyList(),
)
