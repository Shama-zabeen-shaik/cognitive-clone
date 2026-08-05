package com.cognitiveclone.phone.feature.diagnostics

import com.cognitiveclone.phone.core.model.domain.CapabilityState

/**
 * Everything [buildDiagnosticsExportText] needs, decoupled from
 * [DiagnosticsUiState] so the export format can evolve independently of the
 * screen's own view state shape.
 *
 * Deliberately does **not** carry [com.cognitiveclone.phone.core.database.QueuedEventEntity.payloadJson],
 * [com.cognitiveclone.phone.core.database.CheckInRecordEntity.note], or any
 * other free-text field -- only pre-aggregated counts and type labels are
 * passed in, so there is no raw payload/content for this function to
 * accidentally leak into a share-sheet target outside the app (see this
 * project's metadata-only privacy convention, e.g.
 * [com.cognitiveclone.phone.core.common.RedactedLogger]'s doc comment).
 */
data class DiagnosticsExportInput(
    val deviceId: String?,
    val connectionStatus: String,
    val lastError: String?,
    val activeQueueSize: Int,
    val totalQueueSize: Int,
    val maxQueueSize: Int,
    val lastSyncAtEpochMs: Long?,
    val lastAcknowledgedEventAtRaw: String?,
    val capabilities: Map<String, CapabilityState>,
    /** eventType -> count, already aggregated -- never a raw payload. */
    val recentEventTypeCounts: Map<String, Int>,
    val recentCheckInCount: Int,
    val recentInterventionCount: Int,
    val dataSourceLabel: String,
)

/**
 * Builds the plain-text body for the "Export redacted diagnostics" share
 * action. Pure function (no Android `Context`/`Intent` dependency) so it is
 * unit-testable on the plain JVM: given [DiagnosticsExportInput] -- which
 * itself only ever carries counts/labels, never a raw event payload or
 * check-in note -- this can only ever emit non-sensitive metadata.
 */
fun buildDiagnosticsExportText(input: DiagnosticsExportInput, nowEpochMs: Long): String = buildString {
    appendLine("Cognitive Clone -- Redacted Diagnostics Export")
    appendLine("Generated at (epoch ms): $nowEpochMs")
    appendLine("Data source: ${input.dataSourceLabel}")
    appendLine()

    appendLine("-- Device --")
    appendLine("Device ID: ${input.deviceId ?: "<unknown>"}")
    appendLine()

    appendLine("-- Connection --")
    appendLine("Status: ${input.connectionStatus}")
    appendLine("Last error: ${input.lastError ?: "<none>"}")
    appendLine("Last sync (epoch ms): ${input.lastSyncAtEpochMs ?: "<never>"}")
    appendLine("Last acknowledged event timestamp: ${input.lastAcknowledgedEventAtRaw ?: "<none>"}")
    appendLine()

    appendLine("-- Event queue --")
    appendLine("Active: ${input.activeQueueSize} / ${input.maxQueueSize}")
    appendLine("Total (incl. acked/dead-letter): ${input.totalQueueSize}")
    appendLine()

    appendLine("-- Recent event types (counts only, no payload values) --")
    if (input.recentEventTypeCounts.isEmpty()) {
        appendLine("<none>")
    } else {
        input.recentEventTypeCounts.entries
            .sortedByDescending { it.value }
            .forEach { (type, count) -> appendLine("$type: $count") }
    }
    appendLine()

    appendLine("-- History counts --")
    appendLine("Recent check-ins: ${input.recentCheckInCount}")
    appendLine("Recent interventions: ${input.recentInterventionCount}")
    appendLine()

    appendLine("-- Capabilities --")
    if (input.capabilities.isEmpty()) {
        appendLine("<none>")
    } else {
        input.capabilities.entries
            .sortedBy { it.key }
            .forEach { (name, state) -> appendLine("$name: $state") }
    }
}
