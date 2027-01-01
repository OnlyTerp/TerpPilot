package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class MultiStepWorkflowTest {
    private class ScriptedBrain(vararg turns: String) : Brain {
        private val queue = ArrayDeque(turns.toList())
        val asked = mutableListOf<String>()
        override val name = "Scripted"
        override val room = 12000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return (queue.removeFirstOrNull() ?: """{"do":"fail","say":"No scripted turn left."}""").also(onText)
        }
    }

    private fun screenOf(
        rows: List<Row>,
        app: String,
        pack: String,
        title: String = app,
        dialog: List<String>? = null,
        url: String = "",
        partial: Boolean = false,
    ) = Seen(
        key = 10, pack = pack, app = app, title = title, url = url, rows = rows,
        focus = null, selection = null, dialog = dialog, partial = partial, width = 1080, height = 2400
    )

    @Test fun fullMessengerToYouTubeToMessengerWorkflowExceedsTwelveTurns() = runBlocking {
        val messengerPack = "com.facebook.orca"
        val youtubePack = "com.google.android.youtube"
        val videoUrl = "https://youtu.be/skydive123"
        val msgBox = Row(1, Kind.FIELD, "Message", box = Box(40, 1400, 860, 1520))
        val sendBtn = Row(2, Kind.BUTTON, "Send", box = Box(880, 1400, 1040, 1520))
        val sentMsg = mutableListOf<Row>()
        var phase = "messenger_1"

        val phone = object : FakePhone(listOf(msgBox, sendBtn), "Messenger", messengerPack) {
            override suspend fun open(app: String): Screen {
                did += "open $app"
                key++
                when (app.lowercase()) {
                    "youtube", youtubePack -> {
                        this.app = "YouTube"
                        this.pack = youtubePack
                        this.title = "YouTube"
                        this.dialog = null
                        this.focus = null
                        this.rows = listOf(Row(10, Kind.FIELD, "Search YouTube", box = Box(40, 100, 900, 220)))
                        phase = "youtube_home"
                    }
                    "messenger", messengerPack -> {
                        this.app = "Messenger"
                        this.pack = messengerPack
                        this.title = "Alex"
                        this.dialog = null
                        this.focus = null
                        this.rows = sentMsg + listOf(
                            msgBox.copy(value = "", box = Box(40, 2100, 860, 2220)),
                            sendBtn.copy(box = Box(880, 2100, 1040, 2220))
                        )
                        phase = "messenger_2"
                    }
                }
                return this
            }
        }
        phone.title = "Alex"
        phone.height = 2400
        phone.installed = listOf(AppInfo("Messenger", messengerPack), AppInfo("YouTube", youtubePack))
        phone.onKey = { k ->
            if (k == PhoneKey.CLOSE_KEYBOARD && phase == "messenger_1") {
                rows = rows.map {
                    if (it.id == 2) it.copy(box = Box(880, 2100, 1040, 2220))
                    else if (it.id == 1) it.copy(box = Box(40, 2100, 860, 2220))
                    else it
                }
            }
        }
        phone.onPress = { r ->
            when {
                phase == "messenger_1" && r.id == 2 -> {
                    sentMsg += Row(90, Kind.TEXT, row(1)?.value.orEmpty())
                    rows = sentMsg + listOf(msgBox.copy(value = ""), sendBtn.copy(box = Box(880, 2100, 1040, 2220)))
                    phase = "messenger_sent_1"
                }
                phase == "youtube_results" && r.label == "Filters" -> {
                    dialog = listOf("Search filters", "Sort by", "View count", "Apply")
                    rows = listOf(
                        Row(20, Kind.TEXT, "Search filters"),
                        Row(21, Kind.ROW, "View count"),
                        Row(22, Kind.BUTTON, "Apply")
                    )
                    phase = "youtube_filters"
                }
                phase == "youtube_filters" && r.label == "View count" -> {
                    replace(r.copy(selected = true))
                }
                phase == "youtube_filters" && r.label == "Apply" -> {
                    dialog = null
                    rows = listOf(Row(30, Kind.ROW, "OpenAI skydive demo - 2.4M views"))
                    phase = "youtube_sorted"
                }
                phase == "youtube_sorted" && r.id == 30 -> {
                    rows = listOf(
                        Row(40, Kind.TEXT, "OpenAI skydive demo"),
                        Row(41, Kind.BUTTON, "Share")
                    )
                    phase = "youtube_watch"
                }
                phase == "youtube_watch" && r.label == "Share" -> {
                    dialog = listOf("Share", "Copy link", "Quick Share")
                    rows = listOf(
                        Row(50, Kind.TEXT, "Share"),
                        Row(51, Kind.ROW, "Copy link"),
                        Row(52, Kind.ROW, "Quick Share")
                    )
                    phase = "youtube_share"
                }
                phase == "youtube_share" && r.label == "Copy link" -> {
                    clipboard = videoUrl
                    dialog = null
                    rows = listOf(
                        Row(40, Kind.TEXT, "OpenAI skydive demo"),
                        Row(42, Kind.TEXT, "Copied")
                    )
                    phase = "youtube_copied"
                }
                phase == "messenger_2" && r.id == 2 -> {
                    val sent = row(1)?.value.orEmpty()
                    sentMsg += Row(91, Kind.TEXT, "Sent: $sent")
                    rows = sentMsg + listOf(
                        msgBox.copy(value = "", box = Box(40, 2100, 860, 2220)),
                        sendBtn.copy(box = Box(880, 2100, 1040, 2220))
                    )
                    phase = "messenger_sent_2"
                }
            }
        }
        phone.onRead = {
            if (phase == "youtube_home" && row(10)?.value == "OpenAI skydive") {
                rows = listOf(
                    Row(10, Kind.FIELD, "Search YouTube", value = "OpenAI skydive"),
                    Row(11, Kind.BUTTON, "Filters"),
                    Row(12, Kind.ROW, "OpenAI skydive clip - 10K views")
                )
                phase = "youtube_results"
            }
        }

        val brain = ScriptedBrain(
            """{"do":"set","id":1,"value":"Checking YouTube now"}{"do":"look"}""",
            """{"do":"click","id":2}{"do":"look"}""",
            """{"do":"open","app":"YouTube"}""",
            """{"do":"set","id":10,"value":"OpenAI skydive"}{"do":"look"}""",
            """{"do":"click","id":11}{"do":"click","id":99}{"do":"look"}""",
            """{"do":"click","id":21}{"do":"look"}""",
            """{"do":"click","id":22}{"do":"look"}""",
            """{"do":"click","id":30}{"do":"look"}""",
            """{"do":"click","id":41}{"do":"look"}""",
            """{"do":"click","id":51}{"do":"look"}""",
            """{"do":"open","app":"Messenger"}""",
            """{"do":"paste","id":1}{"do":"look"}""",
            """{"do":"click","id":2}{"do":"look"}""",
            """{"do":"done","expect":[{"shows":"Sent: $videoUrl"}],"say":"Sent the message and shared the link back to Messenger."}"""
        )

        val events = mutableListOf<Event>()
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { brain }, { null }, { holds += it; true }, { events += it })
        val goal = "In this Messenger window, write something, send it, and then go to YouTube, search for OpenAI skydive videos, copy the most viewed one, and then share the link back to that Messenger window."
        val result = pilot.run(goal)

        assertEquals("${result.say} | holds=${holds.map { it.question }} | events=$events | did=${phone.did}", Status.DONE, result.status)
        assertEquals(14, brain.asked.size)
        assertTrue("Expected zero repairs, got ${events.filterIsInstance<Event.Repair>()}", events.none { it is Event.Repair })
        assertTrue("Stale trailing click after Filters sheet should never run", phone.did.none { it.contains("99") })
        assertTrue("Prompt in YouTube should record starting app", brain.asked[8].contains("Started in \"Messenger\""))
        assertTrue("Share sheet opener must be approvable", holds.any { it.asked?.shareSheet == true && it.asked.yes && it.action == Event.Hold.Action.OPEN })
        val finalSend = holds.last()
        assertTrue("Final Send approval must include pasted URL", videoUrl in finalSend.question)
        assertTrue(sentMsg.any { it.label == "Checking YouTube now" })
        assertTrue(sentMsg.any { it.label == "Sent: $videoUrl" })
    }

    @Test fun pasteByIdAtCursorUndoPasswordOwnWindowAndForbiddenChange() = runBlocking {
        // Paste by id + undo
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Message", value = "Link: ")), "Messenger", "com.facebook.orca")
        phone.clipboard = "https://youtu.be/abc"
        val brain = ScriptedBrain(
            """{"do":"paste","id":1}{"do":"look"}""",
            """{"do":"done","expect":[{"id":1,"value":"Link: https://youtu.be/abc"}],"say":"Pasted."}"""
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, { true })
        val out = pilot.run("Paste the link into Message")
        assertEquals(Status.DONE, out.status)
        assertEquals("Link: https://youtu.be/abc", phone.row(1)?.value)
        assertTrue(out.undo)
        assertEquals(Status.DONE, pilot.run("undo").status)
        assertEquals("Link: ", phone.row(1)?.value)

        // Paste at cursor (no id)
        phone.focus = 1
        val cursorBrain = ScriptedBrain(
            """{"do":"paste"}{"do":"look"}""",
            """{"do":"done","expect":[{"id":1,"value":"Link: https://youtu.be/abc"}],"say":"Pasted."}"""
        )
        val cursorOut = Pilot(phone, phone, { cursorBrain }, { null }, { true }).run("Paste it")
        assertEquals(Status.DONE, cursorOut.status)
        assertEquals("Link: https://youtu.be/abc", phone.row(1)?.value)

        // Password field refusal
        val pwPhone = FakePhone(listOf(Row(1, Kind.FIELD, "Password", secret = true)), "Bank", "example.bank")
        pwPhone.focus = 1
        pwPhone.clipboard = "should-not-paste"
        val pwBrain = ScriptedBrain("""{"do":"paste","id":1}""", """{"do":"fail","say":"stopped"}""")
        val pwResult = Pilot(pwPhone, pwPhone, { pwBrain }, { null }, { true }).run("Paste into the field")
        assertEquals(Status.FAIL, pwResult.status)
        assertTrue("Expected PASSWORD_FIELD in repair prompt, got ${pwBrain.asked}", pwBrain.asked.size >= 2 && Line.Key.PASSWORD_FIELD.english in pwBrain.asked[1])
        assertTrue(pwPhone.did.isEmpty())

        // Own-window gating
        val ownPhone = FakePhone(listOf(Row(1, Kind.FIELD, "Request")), "TerpPilot", "com.onlyterp.terppilot")
        ownPhone.focus = 1
        val ownPrompt = Gate.riskPrompt(Step("do" to "paste", "id" to 1), ownPhone)
        assertNotNull(ownPrompt)
        assertTrue("clipboard" in ownPrompt!!.render(Line::toString))

        // Paste into an ordinary field is also approval-gated: the clipboard can be private.
        val ordinaryPhone = FakePhone(listOf(Row(1, Kind.FIELD, "Title")), "Notes", "example.notes")
        ordinaryPhone.focus = 1
        val ordinaryPrompt = Gate.riskPrompt(Step("do" to "paste", "id" to 1), ordinaryPhone)
        assertNotNull(ordinaryPrompt)
        assertTrue("clipboard" in ordinaryPrompt!!.render(Line::toString))

        // forbiddenChange blocks paste into protected field
        val notePhone = FakePhone(listOf(Row(1, Kind.FIELD, "Title")), "Notes", "example.notes")
        notePhone.focus = 1
        assertEquals(Line.Key.RULED_OUT_CHANGE, Gate.ruledOutLine(Step("do" to "paste", "id" to 1), notePhone, "Do not change the Title")?.key)
    }

    @Test fun shareSheetAndCopyShareLinkEnforceStrictBoundaries() {
        val shareBtn = Row(1, Kind.BUTTON, "Share")
        val ytWatch = screenOf(listOf(Row(2, Kind.TEXT, "Video"), shareBtn), "YouTube", "com.google.android.youtube")
        val shareFacts = Facts.read(Step("do" to "click", "id" to 1), ytWatch, shareBtn)!!
        assertTrue(shareFacts.shareSheet)
        assertTrue(shareFacts.yes)

        val menuShare = Row(1, Kind.ROW, "Share video")
        val ytMenu = screenOf(listOf(Row(2, Kind.TEXT, "More actions"), menuShare), "YouTube", "com.google.android.youtube", dialog = listOf("More actions", "Share video"))
        assertTrue(Facts.read(Step("do" to "click", "id" to 1), ytMenu, menuShare)!!.shareSheet)

        val hold = Event.Hold("Press \"Share\" in YouTube?", asked = shareFacts, action = Event.Hold.Action.OPEN)
        assertEquals(true, Trust.confirmation("press it", "en", hold))
        assertEquals(true, Trust.confirmation("tap it", "en", hold))
        assertEquals(true, Trust.confirmation("open share", "en", hold))

        val rejected = listOf(
            ytWatch.copy(pack = "com.android.chrome"),
            ytWatch.copy(pack = "example.player"),
            ytWatch.copy(partial = true),
            ytWatch.copy(url = "https://youtube.com/watch?v=1"),
            ytWatch.copy(rows = ytWatch.rows + Row(3, Kind.FIELD, "PW", secret = true)),
            ytWatch.copy(rows = ytWatch.rows + Row(3, Kind.LINK, "Ad", web = true)),
            ytWatch.copy(rows = ytWatch.rows + Row(3, Kind.FIELD, "Comment", value = "hi")),
            ytWatch.copy(rows = ytWatch.rows + Row(3, Kind.TEXT, "$9.99")),
            ytWatch.copy(rows = ytWatch.rows + Row(3, Kind.TEXT, "Payment")),
            ytWatch.copy(dialog = listOf("Could not share"))
        )
        for (bad in rejected) {
            val f = Facts.read(Step("do" to "click", "id" to 1), bad, shareBtn)!!
            assertFalse("Should reject ${bad.pack} ${bad.dialog} ${bad.rows.last().label}", f.shareSheet)
            assertFalse(f.yes)
        }

        // copyShareLink allows Copy link in clean YouTube share sheet, rejects error/non-YouTube/receivers
        val ytShareSheet = FakePhone(
            listOf(Row(1, Kind.ROW, "Copy link"), Row(2, Kind.ROW, "Quick Share"), Row(3, Kind.ROW, "WhatsApp")),
            "YouTube",
            "com.google.android.youtube"
        ).apply { dialog = listOf("Share", "Copy link", "Quick Share", "WhatsApp") }
        assertNotNull(Gate.riskPrompt(Step("do" to "click", "id" to 1), ytShareSheet))
        assertNotNull(Gate.riskPrompt(Step("do" to "click", "id" to 2), ytShareSheet))
        assertNotNull(Gate.riskPrompt(Step("do" to "click", "id" to 3), ytShareSheet))
        ytShareSheet.dialog = listOf("Could not copy")
        assertNotNull(Gate.riskPrompt(Step("do" to "click", "id" to 1), ytShareSheet))
        ytShareSheet.dialog = listOf("Share", "Copy link")
        ytShareSheet.pack = "com.android.chrome"
        assertNotNull(Gate.riskPrompt(Step("do" to "click", "id" to 1), ytShareSheet))
    }

    @Test fun waitingMarkingAndScrollingDoNotResetRepairs() = runBlocking {
        val missing = """{"do":"click","id":99}{"do":"look"}"""
        val idleSteps = listOf(
            """{"do":"wait","seconds":0}""",
            """{"do":"mark","id":1}""",
            """{"do":"scroll","way":"down"}"""
        )
        for (step in idleSteps) {
            val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Message")))
            val brain = ScriptedBrain(*Array(4) { step + missing })
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { null }, { true }, { events += it })
            assertEquals(step, Status.UNPROVEN, pilot.run("Do something").status)
            assertEquals(step, 3, events.count { it is Event.Did && it.ok })
            assertEquals(step, 2, events.count { it is Event.Repair })
        }

        // Completing a separate waiting turn between mistakes also leaves the count alone.
        val wait = """{"do":"wait","seconds":0}{"do":"look"}"""
        val phone = FakePhone()
        val brain = ScriptedBrain(missing, wait, missing, wait, missing)
        val events = mutableListOf<Event>()
        val pilot = Pilot(phone, phone, { brain }, { null }, { true }, { events += it })
        assertEquals(Status.UNPROVEN, pilot.run("Do something").status)
        assertEquals(2, events.count { it is Event.Repair })
    }

    @Test fun consecutiveRepairsResetAfterProgressButZeroProgressStopsAtTwo() = runBlocking {
        // 0 progress: stops after 2 repairs
        val zeroPhone = FakePhone(listOf(Row(1, Kind.FIELD, "Message")))
        val zeroEvents = mutableListOf<Event>()
        val zeroBrain = ScriptedBrain(
            """{"do":"click","id":99}{"do":"look"}""",
            """{"do":"click","id":99}{"do":"look"}""",
            """{"do":"click","id":99}{"do":"look"}""",
            """{"do":"click","id":99}{"do":"look"}"""
        )
        val zeroRes = Pilot(zeroPhone, zeroPhone, { zeroBrain }, { null }, { true }, { zeroEvents += it }).run("Do something")
        assertEquals(Status.UNPROVEN, zeroRes.status)
        assertEquals(2, zeroEvents.count { it is Event.Repair })

        // Progressing turns reset consecutive repairs, allowing 4 spaced transient errors
        val progPhone = FakePhone(listOf(Row(1, Kind.FIELD, "Note")))
        val progEvents = mutableListOf<Event>()
        val progBrain = ScriptedBrain(
            """{"do":"set","id":1,"value":"a"}{"do":"click","id":99}{"do":"look"}""",
            """{"do":"set","id":1,"value":"b"}{"do":"click","id":99}{"do":"look"}""",
            """{"do":"set","id":1,"value":"c"}{"do":"click","id":99}{"do":"look"}""",
            """{"do":"set","id":1,"value":"d"}{"do":"click","id":99}{"do":"look"}""",
            """{"do":"done","expect":[{"id":1,"value":"d"}],"say":"Finished."}"""
        )
        val progRes = Pilot(progPhone, progPhone, { progBrain }, { null }, { true }, { progEvents += it }).run("Update note")
        assertEquals(Status.DONE, progRes.status)
        assertEquals(4, progEvents.count { it is Event.Repair })
    }
}
