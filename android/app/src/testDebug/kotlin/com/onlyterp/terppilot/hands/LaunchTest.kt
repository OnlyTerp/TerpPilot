package com.onlyterp.terppilot.hands

import com.onlyterp.terppilot.services.opened
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class LaunchTest {
    // The live Android service cannot be started in a host JVM test.
    @Test fun `only opening a link needs a readable browser page`() {
        val source = java.io.File("src/main/kotlin/com/onlyterp/terppilot/hands/Hands.kt").readText()
        assertTrue(source.contains("if (intent.action == Intent.ACTION_VIEW && visible.isBrowser && visible.closed != null) throw Unsure"))
        assertTrue(source.contains("if (address.isBlank()) return shut("))
    }

    @Test fun differentPageInSameAppDoesNotProveLaunch() = runBlocking {
        val page = Page("System", "Sound", "", false, null)
        var sample = 0
        assertFalse(staysInFront {
            val visible = if (++sample <= 3) page else page.copy(title = "Storage")
            opened("com.android.settings", visible, false, "com.android.settings", "Sound")
        })
    }

    @Test fun `a splash that hands off to another app is not a successful launch`() = runBlocking {
        var sample = 0
        assertFalse(staysInFront { ++sample in 3..4 })
    }

    @Test fun `a gap resets the wait and a settled app can still open`() = runBlocking {
        var sample = 0
        assertTrue(staysInFront { ++sample != 5 })
        assertEquals(11, sample)
    }
}
