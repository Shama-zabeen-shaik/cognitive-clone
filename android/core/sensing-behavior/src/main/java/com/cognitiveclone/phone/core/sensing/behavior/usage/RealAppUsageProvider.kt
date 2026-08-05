package com.cognitiveclone.phone.core.sensing.behavior.usage

import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.core.sensing.behavior.di.PackageLevelDiagnosticsEnabled
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Real, on-device [AppUsageProvider] backed by `UsageStatsManager`. Gated
 * behind `CapabilityNames.USAGE_ACCESS == OPERATIONAL` -- Usage Access is a
 * special access the user grants via Settings, already checked by
 * `AndroidCapabilitySource`; this class only reads the result. When not
 * operational, or if the live query throws for any reason, this emits an
 * idle/empty summary rather than crash or claim data it doesn't have.
 *
 * Category mapping uses Android's own `ApplicationInfo.category`
 * (`CATEGORY_*` constants) with a fallback to [AppCategory.OTHER] --
 * deliberately not a hardcoded package-name-to-category table. Note the OS
 * enum has no `CATEGORY_COMMUNICATION` constant, so [AppCategory.COMMUNICATION]
 * can never be produced by this mapping alone; that's a genuine platform
 * limitation, not something worth working around with a hardcoded list.
 *
 * `topPackages` stays empty unless [packageLevelDiagnosticsEnabled] is
 * explicitly true (production DI always binds it false) -- see
 * [AppUsageAggregator.summarize].
 */
@Singleton
class RealAppUsageProvider @Inject constructor(
    @ApplicationContext private val context: Context,
    private val capabilityManager: CapabilityManager,
    @PackageLevelDiagnosticsEnabled private val packageLevelDiagnosticsEnabled: Boolean,
) : AppUsageProvider {

    private val aggregator = AppUsageAggregator()

    override val summary: Flow<AppUsageSummary> = flow {
        while (true) {
            val now = System.currentTimeMillis()
            val windowStart = now - WINDOW_MS
            emit(buildSummary(windowStart, now))
            delay(EMIT_INTERVAL_MS)
        }
    }

    private fun buildSummary(windowStart: Long, now: Long): AppUsageSummary {
        if (capabilityManager.stateOf(CapabilityNames.USAGE_ACCESS) != CapabilityState.OPERATIONAL) {
            return aggregator.summarize(windowStart, now, emptyList(), packageLevelDiagnosticsEnabled)
        }
        return try {
            val entries = queryUsageEntries(windowStart, now)
            aggregator.summarize(windowStart, now, entries, packageLevelDiagnosticsEnabled)
        } catch (e: Exception) {
            // Capability check passed, but the live query still failed --
            // never claim data we don't have, fall back to idle instead.
            aggregator.summarize(windowStart, now, emptyList(), packageLevelDiagnosticsEnabled)
        }
    }

    private fun queryUsageEntries(windowStart: Long, now: Long): List<AppUsageAggregator.AppUsageEntry> {
        val usageStatsManager = context.getSystemService(Context.USAGE_STATS_SERVICE) as? UsageStatsManager
            ?: return emptyList()
        val events = usageStatsManager.queryEvents(windowStart, now)

        val foregroundStarts = mutableMapOf<String, Long>()
        val durations = mutableMapOf<String, Long>()
        val transitionCounts = mutableMapOf<String, Int>()
        val event = UsageEvents.Event()

        while (events.hasNextEvent()) {
            events.getNextEvent(event)
            val pkg = event.packageName ?: continue
            when (event.eventType) {
                UsageEvents.Event.MOVE_TO_FOREGROUND -> {
                    foregroundStarts[pkg] = event.timeStamp
                    transitionCounts[pkg] = (transitionCounts[pkg] ?: 0) + 1
                }
                UsageEvents.Event.MOVE_TO_BACKGROUND -> {
                    val start = foregroundStarts.remove(pkg)
                    if (start != null) {
                        val duration = (event.timeStamp - start).coerceAtLeast(0L)
                        durations[pkg] = (durations[pkg] ?: 0L) + duration
                    }
                }
            }
        }
        // Anything still foregrounded at window end: count duration up to `now`.
        foregroundStarts.forEach { (pkg, start) ->
            val duration = (now - start).coerceAtLeast(0L)
            durations[pkg] = (durations[pkg] ?: 0L) + duration
        }

        return durations.keys.map { pkg ->
            AppUsageAggregator.AppUsageEntry(
                packageName = pkg,
                category = resolveCategory(pkg),
                foregroundDurationMs = durations[pkg] ?: 0L,
                transitionCount = transitionCounts[pkg] ?: 0,
            )
        }
    }

    private fun resolveCategory(packageName: String): AppCategory = try {
        val appInfo = context.packageManager.getApplicationInfo(packageName, 0)
        mapOsCategory(appInfo.category)
    } catch (e: PackageManager.NameNotFoundException) {
        AppCategory.OTHER
    }

    private fun mapOsCategory(category: Int): AppCategory = when (category) {
        ApplicationInfo.CATEGORY_SOCIAL -> AppCategory.SOCIAL
        ApplicationInfo.CATEGORY_PRODUCTIVITY -> AppCategory.PRODUCTIVITY
        ApplicationInfo.CATEGORY_VIDEO,
        ApplicationInfo.CATEGORY_AUDIO,
        ApplicationInfo.CATEGORY_GAME,
        ApplicationInfo.CATEGORY_IMAGE,
        -> AppCategory.ENTERTAINMENT
        else -> AppCategory.OTHER
    }

    private companion object {
        const val WINDOW_MS = 15 * 60 * 1000L
        const val EMIT_INTERVAL_MS = 60_000L
    }
}
