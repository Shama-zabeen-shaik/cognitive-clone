package com.cognitiveclone.phone.feature.intervention

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CognitiveBuddyStateTest {
    @Test fun `meeting safe mode always disables audio by default`() {
        val state = buddyPresentation(BuddyMode.BREATHING_TOGETHER, CognitiveBuddyPreferences(audioAllowed = true, meetingSafeMode = true))
        assertFalse(state.audioEnabled)
    }

    @Test fun `guided breathing remains a user accepted action`() {
        assertTrue(buddyPresentation(BuddyMode.GUIDED_BREATHING_READY).requiresAcceptance)
    }
}
