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
        var beforeReply: (Int) -> Unit = {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            beforeReply(index)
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
        assertEquals(Box(216, 768, 649, 1345), holds[0].at)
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

    private fun path(vararg strokes: List<List<Int>>) =
        Step("do" to "draw", "strokes" to strokes.toList(), "on" to "canvas")

    private fun line(x0: Int, y0: Int, x1: Int, y1: Int) =
        listOf(listOf(x0, y0), listOf(x1, y1))

    @Test fun `sparse strokes cross controls between vertices and secrets take priority`() {
        val send = Row(1, Kind.BUTTON, "Send", box = Box(400, 400, 500, 500))
        val pass = Row(2, Kind.FIELD, "Password", secret = true, box = Box(600, 400, 700, 500))
        val delete = Row(3, Kind.BUTTON, "Delete", box = Box(425, 100, 475, 150))
        val phone = FakePhone(listOf(send, pass, delete))
        val diagonal = line(150, 150, 850, 850)
        val sweep = line(900, 450, 100, 450)
        val vertical = line(450, 600, 450, 0)
        assertEquals(send, Gate.at(path(diagonal), phone, 1000, 1000))
        assertEquals(pass, Gate.at(path(sweep), phone, 1000, 1000))
        assertEquals(delete, Gate.at(path(vertical), phone, 1000, 1000))
        assertEquals(pass, Gate.at(path(diagonal, vertical, sweep), phone, 1000, 1000))
    }

    @Test fun `contacts near misses and pen lifts respect half open bounds`() {
        val pay = Row(1, Kind.BUTTON, "Pay", box = Box(400, 400, 500, 500))
        val phone = FakePhone(listOf(pay, Row(2, Kind.BUTTON, "Empty", box = Box.NONE)))
        fun hit(vararg strokes: List<List<Int>>) = Gate.at(path(*strokes), phone, 1000, 1000)
        assertEquals(pay, hit(line(300, 500, 500, 300))) // touches (400,400)
        assertEquals(pay, hit(line(500, 300, 300, 500)))
        assertNull(hit(line(300, 499, 499, 300))) // x + y = 799
        assertNull(hit(line(400, 600, 600, 400))) // touches only (500,500)
        assertEquals(pay, hit(line(400, 200, 400, 700)))
        assertNull(hit(line(500, 200, 500, 700)))
        assertNull(hit(line(200, 500, 700, 500)))
        assertNull(hit(line(100, 450, 300, 450), line(600, 450, 800, 450)))
        assertEquals(pay, hit(listOf(listOf(400, 400))))
        assertEquals(pay, hit(line(499, 499, 499, 499)))
        assertNull(hit(line(500, 499, 500, 499)))
        assertNull(hit(line(0, 0, 0, 0)))
    }

    private val seeCanvas = """{"do":"see"}"""
    private val drawLine = """{"do":"draw","strokes":[[[250,500],[750,500]]],"on":"canvas"}"""
    private val lookAgain = """{"do":"look"}"""
    private val doneDrawing = """{"do":"done","expect":[{"changed":0}],"say":"Drawn."}"""
    private val unverified = """{"do":"fail","say":"Could not verify."}"""

    @Test fun `large display coordinates agree for mapping and dispatch`() = runBlocking {
        val middle = 1 shl 30
        val send = Row(1, Kind.BUTTON, "Send", box = Box(middle, middle, middle + 1, middle + 1))
        val step = path(listOf(listOf(1000, 1000), listOf(500, 500), listOf(0, 0)))
        assertEquals(send, Gate.at(step, FakePhone(listOf(send)), Int.MAX_VALUE, Int.MAX_VALUE))
        val wide = send.copy(box = send.box.copy(left = Int.MIN_VALUE))
        val diagonal = path(line(1000, 1000, 0, 0))
        assertEquals(wide, Gate.at(diagonal, FakePhone(listOf(wide)), Int.MAX_VALUE, Int.MAX_VALUE))

        val phone = notesPhone(false)
        phone.width = Int.MAX_VALUE
        phone.height = Int.MAX_VALUE
        var drawn = emptyList<Pair<Int, Int>>()
        phone.onDraw = {
            drawn = it.single()
            photo = byteArrayOf(4)
        }
        val brain = ScriptedBrain(listOf(seeCanvas, "$step\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.DONE, out.status)
        val last = Int.MAX_VALUE - 1
        assertEquals(listOf(last to last, middle to middle, 0 to 0), drawn)
    }

    @Test fun `missing or empty picture requires repair even if a row changed`() = runBlocking {
        for (missing in listOf(null, byteArrayOf())) {
            val phone = notesPhone(false).apply {
                onDraw = {
                    photo = missing
                    replace(rows.first().copy(value = "Updated title"))
                }
            }
            val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing", doneDrawing, unverified))
            val events = mutableListOf<Event>()
            val out = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it }).run("draw a line")
            assertEquals(Status.FAIL, out.status)
            assertEquals(1, phone.did.count { it == "draw 1" })
            assertTrue(brain.prompts.any { Line(Line.Key.CANNOT_TAKE_PICTURE).toString() in it })
            assertEquals(2, events.count { it is Event.Repair })
        }
    }

    @Test fun `after picture comes from the current screen for the same page`() = runBlocking {
        val active = notesPhone(false).apply { photo = byteArrayOf(4) }
        val phone = notesPhone(false).apply { onDraw = { front = active } }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.DONE, out.status)
        assertEquals(2, phone.pictures)
        assertEquals(1, active.pictures)
    }

    @Test fun `switch before capture leaves the new app untouched`() = runBlocking {
        val other = FakePhone(app = "Calendar", pack = "example.calendar")
        val phone = notesPhone(false).apply { onDraw = { front = other } }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.UNPROVEN, out.status)
        assertEquals(2, phone.pictures)
        assertEquals(0, other.pictures)
    }

    @Test fun `read only turn observing another app retires draw proof before a return`() = runBlocking {
        val phone = notesPhone(false)
        val other = FakePhone(app = "Calendar", pack = "example.calendar")
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$lookAgain", lookAgain, doneDrawing))
        brain.beforeReply = { index ->
            if (index == 2) phone.front = other
            if (index == 3) phone.front = phone
        }
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.UNPROVEN, out.status)
        assertEquals(3, brain.prompts.size)
        assertTrue(other.reads > 0)
        assertEquals(0, other.pictures)
    }

    @Test fun `same page click cannot reuse a previous drawing`() = runBlocking {
        val phone = notesPhone(false, withPen = true)
        val click = """{"do":"click","id":3}"""
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$lookAgain", "$click\n$doneDrawing", unverified))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertTrue("draw 1" in phone.did && "press Pen" in phone.did)
        assertEquals(Status.FAIL, out.status)
    }

    @Test fun `unchanged second draw cannot reuse the changed first picture`() = runBlocking {
        val phone = notesPhone(false).apply { onDraw = { photo = byteArrayOf(5) } }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$seeCanvas", "$drawLine\n$lookAgain",
            doneDrawing, unverified))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw two lines")
        assertEquals(2, phone.did.count { it == "draw 1" })
        assertTrue(brain.prompts.any { "Nothing visibly changed on the canvas" in it })
        assertEquals(Status.FAIL, out.status)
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
