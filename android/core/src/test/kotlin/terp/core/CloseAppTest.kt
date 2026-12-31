package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CloseAppTest {
    private class ScriptedBrain(vararg turns: String) : Brain {
        private val queue = ArrayDeque(turns.toList())
        override val name = "Scripted"
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            (queue.removeFirstOrNull() ?: """{"do":"fail","say":"No reply left."}""").also(onText)
    }

    @Test fun oneUiRecentsWorkflowScrollsFindsAndDismissesApp() = runBlocking {
        val phone = FakePhone(
            listOf(Row(1, Kind.TEXT, "Home screen")),
            "One UI Home",
            "com.sec.android.app.launcher"
        ).apply {
            height = 2400
            onKey = { key ->
                if (key == PhoneKey.RECENTS) {
                    title = "Recents"
                    rows = listOf(
                        Row(10, Kind.ROW, "YouTube", box = Box(180, 400, 900, 1800), code = "task_view"),
                        Row(11, Kind.BUTTON, "Close all", box = Box(340, 2000, 740, 2120))
                    )
                }
            }
            onPress = {}
        }
        val origScroll = object {
            var scrolled = false
        }
        val scrollingPhone = object : FakePhone(phone.rows, phone.app, phone.pack) {
            init {
                height = 2400
                onKey = phone.onKey
            }
            override fun scroll(way: Way, row: Row?) {
                did += "scroll ${way.word}"
                if (way == Way.RIGHT && !origScroll.scrolled) {
                    origScroll.scrolled = true
                    rows = listOf(
                        Row(12, Kind.ROW, "Spotify", box = Box(180, 400, 900, 1800), code = "task_view"),
                        Row(11, Kind.BUTTON, "Close all", box = Box(340, 2000, 740, 2120))
                    )
                }
            }
        }
        val brain = ScriptedBrain(
            """{"do":"key","keys":"recents"}{"do":"look"}""",
            """{"do":"scroll","way":"right"}{"do":"look"}""",
            """{"do":"dismiss","id":12}{"do":"look"}""",
            """{"do":"done","expect":[{"gone":"Spotify"}],"say":"Removed Spotify from Recents."}"""
        )
        val result = Pilot(scrollingPhone, scrollingPhone, { brain }, { null }, { true }).run("Close Spotify")
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("key recents", "scroll right", "dismiss Spotify"), scrollingPhone.did)
        assertTrue(scrollingPhone.rows.none { it.label == "Spotify" })
    }

    private fun recents() = FakePhone(
        listOf(
            Row(1, Kind.ROW, "Spotify", box = Box(180, 400, 900, 1800), code = "task_view"),
            Row(2, Kind.TEXT, "One alert")
        ),
        "One UI Home",
        "com.sec.android.app.launcher"
    ).apply { title = "Recents" }

    @Test fun unchangedCardIsNotDismissedTwice() = runBlocking {
        val phone = recents().apply { onDismiss = {} }
        val brain = ScriptedBrain(
            """{"do":"dismiss","id":1}{"do":"look"}""",
            """{"do":"dismiss","id":1}{"do":"look"}""",
            """{"do":"fail","say":"The card is still in Recents."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Close Spotify")

        assertEquals(listOf("dismiss Spotify"), phone.did)
        assertEquals(1, events.count { it is Event.Repair })
        assertEquals(Status.FAIL, result.status)
    }

    @Test fun unrelatedChangeDoesNotProveDismissal() = runBlocking {
        val phone = recents().apply { onDismiss = { replace(Row(2, Kind.TEXT, "Two alerts")) } }
        val brain = ScriptedBrain(
            """{"do":"dismiss","id":1}{"do":"look"}""",
            """{"do":"done","expect":[{"changed":2}],"say":"Removed Spotify from Recents."}""",
            """{"do":"fail","say":"The card is still in Recents."}"""
        )
        val events = mutableListOf<Event>()
        val result = Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Close Spotify")

        assertEquals(listOf("dismiss Spotify"), phone.did)
        assertTrue(phone.rows.any { it.label == "Spotify" })
        assertEquals(1, events.count { it is Event.Repair })
        assertEquals(Status.FAIL, result.status)
    }

    @Test fun plannerDistinguishesRecentsRemovalFromStoppingAProcess() {
        assertFalse("app info" in Prompts.planner.lowercase())
        assertTrue("Never substitute Force stop" in Prompts.planner)
        assertTrue("Removing a card does not prove the app stopped running" in Prompts.planner)
    }

    @Test fun dismissBoundariesAndRefusals() {
        val cardBox = Box(180, 400, 900, 1800)
        // Allowed on clean One UI / AOSP Recents card
        val recents = FakePhone(
            listOf(
                Row(1, Kind.ROW, "Spotify", box = cardBox, code = "snapshot"),
                Row(2, Kind.BUTTON, "Close all", box = Box(340, 2000, 740, 2120))
            ),
            "One UI Home",
            "com.sec.android.app.launcher"
        ).apply { title = "Recents" }
        assertNotNull(Gate.riskPrompt(Step("do" to "dismiss", "id" to 1), recents))

        // Gated on Close all button
        assertNotNull(Gate.riskPrompt(Step("do" to "dismiss", "id" to 2), recents))

        // Gated on Home screen without Recents markers or task/recent/snapshot code
        val home = FakePhone(
            listOf(Row(1, Kind.ROW, "Spotify", box = cardBox)),
            "One UI Home",
            "com.sec.android.app.launcher"
        ).apply { title = "Home" }
        assertNotNull(Gate.riskPrompt(Step("do" to "dismiss", "id" to 1), home))

        // Gated in non-launcher app
        val notes = FakePhone(
            listOf(Row(1, Kind.ROW, "Shopping list", box = cardBox, code = "task_item"), Row(2, Kind.BUTTON, "Close all")),
            "Notes",
            "example.notes"
        )
        assertNotNull(Gate.riskPrompt(Step("do" to "dismiss", "id" to 1), notes))

        // Secret row refused
        val secretCard = FakePhone(
            listOf(Row(1, Kind.ROW, "Password", box = cardBox, secret = true), Row(2, Kind.BUTTON, "Close all")),
            "One UI Home",
            "com.sec.android.app.launcher"
        )
        val pwPrompt = Gate.riskPrompt(Step("do" to "dismiss", "id" to 1), secretCard)
        assertNotNull(pwPrompt)
        assertTrue(Line.Key.GATE_USE_PASSWORD.english.substringBefore('%') in pwPrompt!!.render(Line::toString))

        // Refused by "Don't close Spotify" and "Don't dismiss ..."
        assertEquals(Line.Key.RULED_OUT_CLOSE, Gate.ruledOutLine(Step("do" to "dismiss", "id" to 1), recents, "Don't close Spotify")?.key)
        assertEquals(Line.Key.RULED_OUT_REMOVE, Gate.ruledOutLine(Step("do" to "dismiss", "id" to 1), recents, "Don't dismiss that app")?.key)
    }

    @Test fun appInfoForceStopAndConfirmDialogAreApprovable() {
        // "App info" in One UI Recents popup menu is not blocked by WHY_SHORTCUT
        val popup = FakePhone(
            listOf(Row(1, Kind.ROW, "App info"), Row(2, Kind.ROW, "Lock this app")),
            "One UI Home",
            "com.sec.android.app.launcher"
        ).apply { dialog = listOf("Spotify", "App info", "Lock this app") }
        val appInfoPrompt = Gate.riskPrompt(Step("do" to "click", "id" to 1), popup)
        assertFalse(appInfoPrompt?.render(Line::toString)?.contains(Line.Key.WHY_SHORTCUT.english) == true)

        // "Force stop" in App info stays gated but is approvable (asked.yes == true)
        val forceBtn = Row(1, Kind.BUTTON, "Force stop")
        val appInfo = Seen(
            key = 5, pack = "com.android.settings", app = "Settings", title = "App info",
            url = "", rows = listOf(Row(2, Kind.TEXT, "Spotify"), forceBtn),
            focus = null, selection = null, dialog = null, partial = false, width = 1080, height = 2400
        )
        val forcePrompt = Gate.riskPrompt(Step("do" to "click", "id" to 1), FakePhone(appInfo.rows, "Settings", "com.android.settings").apply { title = "App info" })
        assertNotNull(forcePrompt)
        val forceFacts = Facts.read(Step("do" to "click", "id" to 1), appInfo, forceBtn)!!
        assertTrue(forceFacts.yes)

        // "OK" in "Force stop?" confirmation dialog sets forceStopConfirm == true and yes == true
        val okBtn = Row(1, Kind.BUTTON, "OK")
        val confirmDialog = Seen(
            key = 6, pack = "com.android.settings", app = "Settings", title = "App info",
            url = "", rows = listOf(Row(2, Kind.TEXT, "Force stop?"), okBtn),
            focus = null, selection = null, dialog = listOf("Force stop?", "If you force stop an app, it may misbehave."),
            partial = false, width = 1080, height = 2400
        )
        val confirmFacts = Facts.read(Step("do" to "click", "id" to 1), confirmDialog, okBtn)!!
        assertTrue(confirmFacts.forceStopConfirm)
        assertTrue(confirmFacts.yes)

        // "OK" outside a Force stop dialog stays forceStopConfirm == false
        val otherDialog = confirmDialog.copy(dialog = listOf("Erase data?", "This cannot be undone."))
        assertFalse(Facts.read(Step("do" to "click", "id" to 1), otherDialog, okBtn)!!.forceStopConfirm)
    }
}
