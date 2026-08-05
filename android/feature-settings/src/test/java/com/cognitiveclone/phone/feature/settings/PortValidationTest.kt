package com.cognitiveclone.phone.feature.settings

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PortValidationTest {

    @Test
    fun `valid ports are parsed`() {
        assertEquals(1, parseValidPort("1"))
        assertEquals(65535, parseValidPort("65535"))
        assertEquals(8420, parseValidPort("8420"))
        assertEquals(8420, parseValidPort(" 8420 "))
    }

    @Test
    fun `out of range ports are rejected`() {
        assertNull(parseValidPort("0"))
        assertNull(parseValidPort("-1"))
        assertNull(parseValidPort("65536"))
        assertNull(parseValidPort("100000"))
    }

    @Test
    fun `non numeric or blank input is rejected`() {
        assertNull(parseValidPort(""))
        assertNull(parseValidPort("   "))
        assertNull(parseValidPort("abc"))
        assertNull(parseValidPort("84.20"))
        assertNull(parseValidPort("84 20"))
    }
}
