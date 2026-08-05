package com.cognitiveclone.phone.feature.context

import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import org.junit.Assert.assertEquals
import org.junit.Test

class LiveContextFormattingTest {

    // ---- formatScore ----------------------------------------------------

    @Test
    fun `formatScore returns not enough data yet for null`() {
        assertEquals("Not enough data yet", LiveContextFormatting.formatScore(null))
    }

    @Test
    fun `formatScore renders a percentage for a present score`() {
        assertEquals("50%", LiveContextFormatting.formatScore(0.5))
    }

    @Test
    fun `formatScore truncates rather than rounds`() {
        assertEquals("56%", LiveContextFormatting.formatScore(0.567))
    }

    @Test
    fun `formatScore handles the boundaries`() {
        assertEquals("0%", LiveContextFormatting.formatScore(0.0))
        assertEquals("100%", LiveContextFormatting.formatScore(1.0))
    }

    // ---- dataSourceLabel --------------------------------------------------

    @Test
    fun `dataSourceLabel is Live only when aggregator active and connected`() {
        assertEquals(
            "Live",
            LiveContextFormatting.dataSourceLabel(aggregatorActive = true, connectionStatus = ConnectionStatus.CONNECTED),
        )
    }

    @Test
    fun `dataSourceLabel is not validated when aggregator inactive even if connected`() {
        assertEquals(
            "Not yet validated on physical device",
            LiveContextFormatting.dataSourceLabel(aggregatorActive = false, connectionStatus = ConnectionStatus.CONNECTED),
        )
    }

    @Test
    fun `dataSourceLabel is not validated when aggregator active but not connected`() {
        assertEquals(
            "Not yet validated on physical device",
            LiveContextFormatting.dataSourceLabel(aggregatorActive = true, connectionStatus = ConnectionStatus.RECONNECTING),
        )
    }

    @Test
    fun `dataSourceLabel is not validated when neither holds`() {
        assertEquals(
            "Not yet validated on physical device",
            LiveContextFormatting.dataSourceLabel(aggregatorActive = false, connectionStatus = ConnectionStatus.DISCONNECTED),
        )
    }

    // ---- placeDisplayLabel --------------------------------------------------

    @Test
    fun `placeDisplayLabel shows Not configured for UNKNOWN`() {
        assertEquals("Not configured", LiveContextFormatting.placeDisplayLabel(SemanticPlaceType.UNKNOWN, ""))
    }

    @Test
    fun `placeDisplayLabel prefers the user label when present`() {
        assertEquals("My Home Office", LiveContextFormatting.placeDisplayLabel(SemanticPlaceType.HOME, "My Home Office"))
    }

    @Test
    fun `placeDisplayLabel falls back to the type name when label is blank`() {
        assertEquals("Office", LiveContextFormatting.placeDisplayLabel(SemanticPlaceType.OFFICE, ""))
    }

    // ---- formatBatteryPercent --------------------------------------------------

    @Test
    fun `formatBatteryPercent shows Unknown for a negative read`() {
        assertEquals("Unknown", LiveContextFormatting.formatBatteryPercent(-1))
    }

    @Test
    fun `formatBatteryPercent renders a normal percentage`() {
        assertEquals("42%", LiveContextFormatting.formatBatteryPercent(42))
    }
}
