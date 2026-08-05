package com.cognitiveclone.phone.core.sensing.behavior.usage

import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary

/**
 * Pure, Android-framework-free bucketing logic behind [RealAppUsageProvider].
 * Given a resolved list of per-app usage entries (package name already
 * mapped to [AppCategory] by the caller, via `PackageManager`'s
 * `ApplicationInfo.category`), sums durations into the five
 * [AppUsageSummary] category buckets and computes the aggregate fields --
 * kept separate from the `UsageStatsManager` glue so the bucketing math is
 * unit-testable without Robolectric.
 */
class AppUsageAggregator {

    /** One resolved app's usage within the window, already category-mapped by the caller. */
    data class AppUsageEntry(
        val packageName: String,
        val category: AppCategory,
        val foregroundDurationMs: Long,
        val transitionCount: Int,
    )

    /**
     * [packageLevelDiagnosticsEnabled] gates [AppUsageSummary.topPackages]
     * -- it stays empty regardless of how much usage data is present
     * unless this is explicitly true (the module's package-name-reporting
     * opt-in; production DI always binds it false).
     */
    fun summarize(
        windowStartEpochMs: Long,
        windowEndEpochMs: Long,
        entries: List<AppUsageEntry>,
        packageLevelDiagnosticsEnabled: Boolean,
    ): AppUsageSummary {
        if (entries.isEmpty()) {
            return AppUsageSummary(
                windowStartEpochMs = windowStartEpochMs,
                windowEndEpochMs = windowEndEpochMs,
                foregroundDurationMs = 0L,
                foregroundTransitionCount = 0,
                distinctAppCount = 0,
                rapidSwitchingRatePerMinute = 0.0,
                dominantCategory = AppCategory.OTHER,
                productivityDurationMs = 0L,
                communicationDurationMs = 0L,
                socialDurationMs = 0L,
                entertainmentDurationMs = 0L,
                otherDurationMs = 0L,
                topPackages = emptyList(),
            )
        }

        var productivityMs = 0L
        var communicationMs = 0L
        var socialMs = 0L
        var entertainmentMs = 0L
        var otherMs = 0L
        var totalForegroundMs = 0L
        var totalTransitions = 0

        for (entry in entries) {
            totalForegroundMs += entry.foregroundDurationMs
            totalTransitions += entry.transitionCount
            when (entry.category) {
                AppCategory.PRODUCTIVITY -> productivityMs += entry.foregroundDurationMs
                AppCategory.COMMUNICATION -> communicationMs += entry.foregroundDurationMs
                AppCategory.SOCIAL -> socialMs += entry.foregroundDurationMs
                AppCategory.ENTERTAINMENT -> entertainmentMs += entry.foregroundDurationMs
                AppCategory.OTHER -> otherMs += entry.foregroundDurationMs
            }
        }

        val dominantCategory = listOf(
            AppCategory.PRODUCTIVITY to productivityMs,
            AppCategory.COMMUNICATION to communicationMs,
            AppCategory.SOCIAL to socialMs,
            AppCategory.ENTERTAINMENT to entertainmentMs,
            AppCategory.OTHER to otherMs,
        ).maxByOrNull { it.second }!!.first

        val windowMinutes = (windowEndEpochMs - windowStartEpochMs) / 60_000.0
        val rapidSwitchingRatePerMinute = if (windowMinutes > 0) totalTransitions / windowMinutes else 0.0

        val topPackages = if (packageLevelDiagnosticsEnabled) {
            entries.sortedByDescending { it.foregroundDurationMs }.map { it.packageName }
        } else {
            emptyList()
        }

        return AppUsageSummary(
            windowStartEpochMs = windowStartEpochMs,
            windowEndEpochMs = windowEndEpochMs,
            foregroundDurationMs = totalForegroundMs,
            foregroundTransitionCount = totalTransitions,
            distinctAppCount = entries.size,
            rapidSwitchingRatePerMinute = rapidSwitchingRatePerMinute,
            dominantCategory = dominantCategory,
            productivityDurationMs = productivityMs,
            communicationDurationMs = communicationMs,
            socialDurationMs = socialMs,
            entertainmentDurationMs = entertainmentMs,
            otherDurationMs = otherMs,
            topPackages = topPackages,
        )
    }
}
