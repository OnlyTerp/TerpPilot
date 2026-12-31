package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CanvasDrawTest {
    private class ScriptedBrain(private val replies: List<String>, override val sees: Boolean = true) : Brain {
        override val name = "scripted"
        override val room = 24_000
        val prompts = mutableListOf<String>()
        private var index = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            val reply = replies.getOrElse(index++) { """{"do":"fail","say":"no more replies"}""" }
            onText(reply)
            return reply
        }
        override fun fresh() {}
    }

    private fun notesPhone(keyboardOpen: Boolean = true, withPen: Boolean = false): FakePhone {
        val rows = buildList {
            add(Row(1, Kind.FIELD, "Title", "", box = Box(40, 120, 1000, 220)))
            add(Row(2, Kind.BUTTON, "Folders", box = Box(40, 280, 260, 350)))
            if (withPen) add(Row(3, Kind.BUTTON, "Pen", box = Box(820, 280, 980, 350)))
            add(Row(4, Kind.TEXT, "Canvas", box = Box(0, 400, 1080, 1800)))
        }
        return FakePhone(rows, "Samsung Notes", "com.samsung.android.app.notes").apply {
            this.keyboardOpen = keyboardOpen
            this.focus = 1
            this.photo = byteArrayOf(1, 2, 3)
            onKey = { k -> if (k == PhoneKey.CLOSE_KEYBOARD) this.keyboardOpen = false }
        }
    }

    @Test fun `close keyboard hint then see then multi stroke draw finishes with changed 0`() = runBlocking {
        val phone = notesPhone(keyboardOpen = true)
        val holds = mutableListOf<Event.Hold>()
        var drawn: List<List<Pair<Int, Int>>>? = null
        phone.onDraw = { strokes ->
            drawn = strokes
            photo = byteArrayOf(9, 9, 9)
        }
        val brain = ScriptedBrain(
            listOf(
                """{"do":"see"}""",
                """{"do":"key","keys":"close keyboard"}""" + "\n" + """{"do":"see"}""",
                """{"do":"draw","strokes":[[[200,400],[600,400],[600,700]],[[600,700],[200,700],[200,400]]],"on":"the drawing canvas"}""" + "\n" + """{"do":"look"}""",
                """{"do":"done","expect":[{"changed":0}],"say":"Drew a square."}""",
            )
        )
        // Simulate real capture returning null while keyboard is open.
        val screenPhone = object : FakePhone(phone.rows, phone.app, phone.pack) {
            override var keyboardOpen: Boolean
                get() = phone.keyboardOpen
                set(v) { phone.keyboardOpen = v }
            override suspend fun picture(keep: Boolean): ByteArray? =
                if (phone.keyboardOpen) null else phone.picture(keep)
            override fun key(key: PhoneKey) = phone.key(key)
            override fun draw(strokes: List<List<Pair<Int, Int>>>) = phone.draw(strokes)
        }.apply { focus = 1 }

        val pilot = Pilot(screenPhone, screenPhone, { brain }, { brain }, { h ->
            holds += h
            true
        })
        val out = pilot.run("draw a square on screen")
        assertEquals(Status.DONE, out.status)
        assertTrue(
            "Expected keyboard-open hint in prompt, got: ${brain.prompts[1]}",
            "keyboard is open" in brain.prompts[1] && "close keyboard" in brain.prompts[1]
        )
        assertEquals(1, holds.size)
        assertEquals(Event.Hold.Action.SWIPE, holds[0].action)
        assertEquals(true, holds[0].asked?.yes)
        assertNotNull(drawn)
        assertEquals(2, drawn!!.size)
        assertEquals(216 to 768, drawn!![0][0])
        assertEquals(648 to 1344, drawn!![1][0])
    }

    @Test fun `unchanged canvas triggers repairable trouble so model switches to pen mode`() = runBlocking {
        val phone = notesPhone(keyboardOpen = false, withPen = true)
        val events = mutableListOf<Event>()
        var penEnabled = false
        phone.onPress = { r -> if (r.label == "Pen") penEnabled = true }
        phone.onDraw = {
            if (penEnabled) photo = byteArrayOf(7, 8, 9)
        }
        val brain = ScriptedBrain(
            listOf(
                """{"do":"see"}""",
                """{"do":"draw","strokes":[[[250,500],[750,500]]],"on":"the drawing canvas"}""" + "\n" + """{"do":"look"}""",
                """{"do":"click","id":3}""" + "\n" + """{"do":"see"}""",
                """{"do":"draw","strokes":[[[250,500],[750,500]]],"on":"the drawing canvas"}""" + "\n" + """{"do":"look"}""",
                """{"do":"done","expect":[{"changed":0}],"say":"Drawn."}""",
            )
        )
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
        val out = pilot.run("draw a line")
        assertEquals(Status.DONE, out.status)
        assertTrue(penEnabled)
        assertTrue(events.any { it is Event.Repair })
        assertTrue(brain.prompts.any { "Nothing visibly changed on the canvas" in it })
    }

    @Test fun `draw without picture triggers need new picture repair`() = runBlocking {
        val phone = notesPhone(keyboardOpen = false)
        val events = mutableListOf<Event>()
        val brain = ScriptedBrain(
            listOf(
                """{"do":"draw","strokes":[[[200,500],[500,500]]],"on":"the drawing canvas"}""" + "\n" + """{"do":"look"}""",
                """{"do":"fail","say":"needed a picture"}""",
            )
        )
        val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
        val out = pilot.run("draw a line")
        assertEquals(Status.FAIL, out.status)
        assertTrue(events.any { it is Event.Repair })
        assertFalse(phone.did.any { it.startsWith("draw") })
    }

    @Test fun `gate at finds send or secret row under draw stroke and ignores bare canvas`() {
        val send = Row(10, Kind.BUTTON, "Send", box = Box(800, 1600, 1000, 1750))
        val pass = Row(11, Kind.FIELD, "Password", secret = true, box = Box(100, 400, 600, 520))
        val canvas = Row(12, Kind.TEXT, "Canvas", box = Box(0, 300, 1080, 1800))
        val phone = FakePhone(listOf(canvas, send, pass))

        val bare = Step("do" to "draw", "strokes" to listOf(listOf(listOf(200, 500), listOf(500, 500))), "on" to "canvas")
        assertNull(Gate.at(bare, phone, 1080, 1920))

        val hitsSend = Step("do" to "draw", "strokes" to listOf(listOf(listOf(200, 500), listOf(850, 870))), "on" to "canvas")
        assertEquals(send, Gate.at(hitsSend, phone, 1080, 1920))

        val hitsSecret = Step("do" to "draw", "strokes" to listOf(listOf(listOf(200, 230), listOf(500, 230))), "on" to "canvas")
        assertEquals(pass, Gate.at(hitsSecret, phone, 1080, 1920))
    }

    @Test fun `ruled out blocks draw when user forbids touching`() {
        val phone = notesPhone(keyboardOpen = false)
        val draw = Step("do" to "draw", "strokes" to listOf(listOf(listOf(200, 500), listOf(500, 500))), "on" to "canvas")
        assertNotNull(Gate.ruledOut(draw, phone, "don't change anything"))
        assertNotNull(Gate.ruledOut(draw, phone, "don't send it"))
    }

    @Test fun `invalid draw strokes fail validation before execution`() = runBlocking {
        val phone = notesPhone(keyboardOpen = false)
        val badSteps = listOf(
            """{"do":"draw","strokes":[],"on":"canvas"}""",
            """{"do":"draw","strokes":[[[100,100]]],"on":"canvas"}""",
            """{"do":"draw","strokes":[[[100,100],[1001,200]]],"on":"canvas"}""",
            """{"do":"draw","strokes":[[[-1,100],[200,200]]],"on":"canvas"}""",
            """{"do":"draw","strokes":""" + (1..17).joinToString(",", "[", "]") { "[[100,100],[200,200]]" } + ""","on":"canvas"}""",
            """{"do":"draw","strokes":[""" + (1..65).joinToString(",", "[", "]") { "[100,100]" } + """],"on":"canvas"}""",
        )
        for (bad in badSteps) {
            val brain = ScriptedBrain(listOf("""{"do":"see"}""", bad, """{"do":"fail","say":"invalid"}"""))
            val events = mutableListOf<Event>()
            val pilot = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it })
            val out = pilot.run("draw something")
            assertEquals(bad, Status.FAIL, out.status)
            assertTrue("Expected repair for $bad", events.any { it is Event.Repair })
            assertFalse("Should not execute $bad", phone.did.any { it.startsWith("draw") })
        }
    }
}
