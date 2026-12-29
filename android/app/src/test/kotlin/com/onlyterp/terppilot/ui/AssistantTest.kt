package com.onlyterp.terppilot.ui

import org.junit.Assert.*
import org.junit.Test
import org.w3c.dom.Element
import terp.core.View
import terp.core.View.Mode
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory

class AssistantTest {
    @Test fun firstDownMustFollowFocusOrNewIntentByHalfASecond() {
        assertFalse(touchCounts(9_999, 10_000))
        assertFalse(touchCounts(10_499, 10_000))
        assertTrue(touchCounts(10_500, 10_000))
        assertFalse(touchCounts(10_500, 10_001))
        assertFalse(touchCounts(10_500, null))
    }

    @Test fun heldKeysDoNotCountButTheKeyboardCanDelete() {
        assertFalse(keyCounts(9_999, 10_000))
        assertTrue(keyCounts(10_000, 10_000))
        assertTrue(keyCounts(0, 10_000))
        assertFalse(keyCounts(0, null))
    }

    private fun choices(before: View, current: View = before, unlocked: Boolean = true, ready: Boolean = true, bubble: Boolean = true) =
        Assist.entries.filter { allowed(it, before, current, unlocked, ready, bubble) }.toSet()

    @Test fun lockedMeansNoActionsEvenOnTheWayOut() {
        for (mode in Mode.entries) assertTrue(choices(View(mode), unlocked = false).isEmpty())
    }

    @Test fun aQuestionCanOnlyBeShownEvenIfItJustArrived() {
        for (waiting in listOf(View(Mode.ASKING), View(question = "Send?"), View(Mode.WORKING, question = "Send?"))) {
            assertEquals(setOf(Assist.Show), choices(waiting))
            assertEquals(setOf(Assist.Show), choices(View(), waiting))
        }
    }

    @Test fun noListeningWithoutTheBubbleOrDuringSetup() {
        for (mode in listOf(Mode.IDLE, Mode.DONE)) {
            val idle = View(mode)
            assertEquals(setOf(Assist.Open, Assist.Talk, Assist.Type, Assist.Run), choices(idle))
            assertEquals(setOf(Assist.Open, Assist.Type, Assist.Run), choices(idle, bubble = false))
            assertEquals(setOf(Assist.Open), choices(idle, ready = false))
            assertEquals(setOf(Assist.Open), choices(idle, idle.copy(run = 1)))
        }
    }

    @Test fun stopOnlyAppliesToTheSameWork() {
        for (mode in listOf(Mode.LISTENING, Mode.WORKING)) {
            val active = View(mode, run = 2)
            assertEquals(if (mode == Mode.LISTENING) setOf(Assist.Stop, Assist.Done) else setOf(Assist.Stop), choices(active, active.copy(heard = "Morning")))
            assertTrue(choices(active, active.copy(run = 3)).isEmpty())
            assertTrue(choices(View(), active).isEmpty())
        }
    }

    @Test fun onlyAndroidMayStartTheAssistant() {
        val manifest = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(File("src/main/AndroidManifest.xml"))
        val activities = manifest.getElementsByTagName("activity")
        val door = (0 until activities.length).map { activities.item(it) as Element }.single { it.getAttribute("android:name") == ".ui.Assistant" }
        assertEquals("true", door.getAttribute("android:exported"))
        assertEquals("android.permission.STATUS_BAR_SERVICE", door.getAttribute("android:permission"))
        assertNotEquals("true", door.getAttribute("android:showWhenLocked"))
        assertEquals("true", door.getAttribute("android:excludeFromRecents"))
        val actions = door.getElementsByTagName("action")
        assertEquals(1, actions.length)
        assertEquals("android.intent.action.ASSIST", (actions.item(0) as Element).getAttribute("android:name"))
    }

    @Test fun arrivalsDiscardThePayloadAndNeverStartWork() {
        val source = File("src/main/kotlin/com/onlyterp/terppilot/ui/Assistant.kt").readText()
        val create = source.substringAfter("override fun onCreate").substringBefore("super.onCreate")
        val again = source.substringAfter("override fun onNewIntent").substringBefore("override fun onResume")
        assertTrue(create.contains("setIntent(Intent())"))
        assertTrue(again.contains("super.onNewIntent(Intent())"))
        assertTrue(again.contains("SystemClock.uptimeMillis()"))
        assertFalse(source.contains("intent."))
        assertTrue(source.contains("touchCounts(event.downTime, front)"))
        assertTrue(source.contains("filterTouchesWhenObscured = true"))
        assertTrue(source.contains("session.talk(null)"))
        assertFalse(source.contains("session.answer("))
    }
}
