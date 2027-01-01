package terp.core

import kotlin.math.abs
import kotlin.math.roundToInt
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

    private val paper = 0xff808080.toInt()
    private val ink = 0xff101010.toInt()

    // Rasterize a one-pixel line along its longer axis, only within the requested crop.
    private fun paint(strokes: List<List<Pair<Int, Int>>>, box: Box, pixels: IntArray) {
        for (stroke in strokes) for ((a, b) in stroke.zipWithNext()) {
            val dx = b.first.toDouble() - a.first
            val dy = b.second.toDouble() - a.second
            val wide = abs(dx) >= abs(dy)
            val axis = if (wide) box.left until box.right else box.top until box.bottom
            for (p in axis) {
                val t = if (!wide) (p - a.second) / dy else if (dx != 0.0) (p - a.first) / dx else 0.0
                if (t !in 0.0..1.0) continue
                val x = (a.first + t * dx).roundToInt()
                val y = (a.second + t * dy).roundToInt()
                if (box.has(x, y)) pixels[(y - box.top) * box.width + (x - box.left)] = ink
            }
        }
    }

    private fun notesPhone(withPen: Boolean = false, after: ((Int, Int) -> Int)? = null): FakePhone {
        val rows = buildList {
            add(Row(1, Kind.FIELD, "Title", "", box = Box(40, 120, 1000, 220)))
            add(Row(2, Kind.BUTTON, "Folders", box = Box(40, 280, 260, 350)))
            if (withPen) add(Row(3, Kind.BUTTON, "Pen", box = Box(820, 280, 980, 350)))
            add(Row(4, Kind.TEXT, "Canvas", box = Box(0, 400, 1080, 1800)))
        }
        var drawn = emptyList<List<Pair<Int, Int>>>()
        return FakePhone(rows, "Samsung Notes", "com.samsung.android.app.notes").apply {
            focus = 1
            photo = byteArrayOf(1)
            onDraw = { strokes ->
                drawn = strokes
                photo = byteArrayOf(2)
            }
            onPixels = { image, box ->
                check(box.left >= 0 && box.top >= 0 && box.right <= width && box.bottom <= height)
                check(box.area in 1L..512_000L)
                val pixels = IntArray(box.area.toInt()) { paper }
                if (image.single() == 2.toByte()) {
                    if (after == null) paint(drawn, box, pixels)
                    else for (i in pixels.indices) pixels[i] = after(box.left + i % box.width, box.top + i / box.width)
                }
                Screen.PixelPatch(box.width, box.height, pixels)
            }
        }
    }

    @Test fun `close keyboard then see then multi stroke draw finishes with changed 0`() = runBlocking {
        val phone = notesPhone()
        val holds = mutableListOf<Event.Hold>()
        var drawn: List<List<Pair<Int, Int>>>? = null
        val paintStrokes = phone.onDraw
        phone.onDraw = { strokes ->
            drawn = strokes
            paintStrokes(this, strokes)
        }
        val brain = ScriptedBrain(
            listOf(
                """{"do":"key","keys":"close keyboard"}""" + "\n" + """{"do":"see"}""",
                """{"do":"draw","strokes":[[[200,400],[600,400],[600,700]],[[600,700],[200,700],[200,400]]],"on":"the drawing canvas"}""" + "\n" + """{"do":"look"}""",
                """{"do":"done","expect":[{"changed":0}],"say":"Drew a square."}""",
            )
        )
        val pilot = Pilot(phone, phone, { brain }, { brain }, { h ->
            holds += h
            true
        })
        val out = pilot.run("draw a square on screen")
        assertEquals(Status.DONE, out.status)
        assertEquals(listOf("key close keyboard", "draw 2"), phone.did)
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
        val phone = notesPhone(withPen = true)
        val events = mutableListOf<Event>()
        var penEnabled = false
        phone.onPress = { r -> if (r.label == "Pen") penEnabled = true }
        val paintStrokes = phone.onDraw
        phone.onDraw = { strokes ->
            if (penEnabled) paintStrokes(this, strokes)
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
        val phone = notesPhone()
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

    private suspend fun rejected(phone: FakePhone, draw: String = drawLine) {
        val before = phone.photo!!.copyOf()
        val brain = ScriptedBrain(listOf(seeCanvas, "$draw\n$doneDrawing", doneDrawing, unverified))
        val events = mutableListOf<Event>()
        val out = Pilot(phone, phone, { brain }, { brain }, { true }, emit = { events += it }).run("draw a line")
        assertEquals(Status.FAIL, out.status)
        assertTrue(phone.did.any { it.startsWith("draw ") })
        assertFalse(before.contentEquals(phone.photo))
        assertTrue(brain.prompts.any { "Nothing visibly changed on the canvas" in it })
        assertEquals(2, events.count { it is Event.Repair })
    }

    @Test fun `only the clock changes so the drawing is not done`() = runBlocking {
        rejected(notesPhone { x, y -> if (x in 900..980 && y in 20..55) ink else paper })
    }

    @Test fun `a stroke along the requested line proves the drawing`() = runBlocking {
        val phone = notesPhone()
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.DONE, out.status)
        assertEquals(listOf("draw 1"), phone.did)
    }

    @Test fun `a changed corner inside the diagonal bounding box is not ink along the stroke`() = runBlocking {
        val diagonal = path(line(250, 300, 750, 700))
        rejected(notesPhone { x, y -> if (x in 280..320 && y in 1280..1320) ink else paper }, diagonal.toString())
    }

    @Test fun `reencoding drift and alpha changes do not prove a stroke`() = runBlocking {
        rejected(notesPhone { x, y -> if ((x + y) % 2 == 0) 0x00868686 else 0x007a7a7a })
    }

    @Test fun `unavailable pixels cannot be replaced by different screenshot bytes`() = runBlocking {
        rejected(notesPhone().apply { onPixels = { _, _ -> null } })
    }

    @Test fun `malformed before or after crops fail safely`() = runBlocking {
        for (fault in 0..3) {
            val phone = notesPhone()
            val read = phone.onPixels
            phone.onPixels = { image, box ->
                val patch = read(this, image, box)!!
                val before = image.single() == 1.toByte()
                when {
                    fault == 0 && before -> patch.copy(width = patch.width + 1)
                    fault == 1 && !before -> patch.copy(height = patch.height - 1)
                    fault == 2 && before -> patch.copy(argb = intArrayOf())
                    fault == 3 && !before -> null
                    else -> patch
                }
            }
            rejected(phone)
        }
    }

    @Test fun `a long diagonal uses bounded crops and rejects unrelated changes`() = runBlocking {
        val diagonal = path(line(46, 26, 954, 974)).toString() // (50,50) to (1030,1870)
        val phone = notesPhone().apply { rows = emptyList() }
        val brain = ScriptedBrain(listOf(seeCanvas, "$diagonal\n$doneDrawing"))
        assertEquals(Status.DONE, Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line").status)
        val corner = notesPhone { x, y -> if (x in 900..995 && y in 25..90) ink else paper }
        corner.rows = emptyList()
        rejected(corner, diagonal)
    }

    @Test fun `overlapping strokes cannot count the same changed pixels twice`() = runBlocking {
        val line = line(250, 500, 750, 500)
        rejected(notesPhone { x, y -> if (x in 410..456 && y == 960) ink else paper }, path(line, line).toString())
    }

    @Test fun `an endpoint only blob does not prove a long stroke`() = runBlocking {
        // drawLine goes from (270, 960) to (810, 960): a 12x5 blob at the start supplies 60 changed pixels but only 1 third.
        rejected(notesPhone { x, y -> if (x in 270..281 && y in 958..962) ink else paper })
    }

    @Test fun `a missing second stroke does not prove a multi stroke drawing`() = runBlocking {
        val two = path(line(250, 400, 750, 400), line(250, 600, 750, 600)).toString()
        // Only the top stroke (y = 768) receives ink; the bottom stroke (y = 1152) remains untouched.
        rejected(notesPhone { x, y -> if (x in 270..810 && y in 767..769) ink else paper }, two)
    }

    @Test fun `a dot needs eight distinct contrasting pixels within ten pixels`() = runBlocking {
        suspend fun dot(start: Int, contrast: Int): Boolean {
            val phone = notesPhone { x, y -> if (y == 960 && x in start until start + 8) paper + contrast else paper }
            val page = Seen.read(phone, phone.width, phone.height)
            val paths = listOf(listOf(540 to 960, 540 to 960))
            return DrawProof.changed(phone, page, paths, byteArrayOf(1), byteArrayOf(2))
        }
        assertTrue(dot(543, 24))
        assertFalse(dot(544, 24))
        assertFalse(dot(543, 23))
    }

    @Test fun `repeated long strokes without ink stop requesting crops`() = runBlocking {
        val phone = notesPhone { _, _ -> paper }
        val read = phone.onPixels
        var calls = 0
        phone.onPixels = { image, box ->
            check(++calls <= 128)
            read(this, image, box)
        }
        val page = Seen.read(phone, phone.width, phone.height)
        val paths = List(16) { List(64) { if (it % 2 == 0) 50 to 50 else 1030 to 1870 } }
        assertFalse(DrawProof.changed(phone, page, paths, byteArrayOf(1), byteArrayOf(2)))
        assertTrue(calls > 0)
    }

    @Test fun `a failed repair does not let a new title prove a failed drawing`() = runBlocking {
        val phone = notesPhone { _, _ -> paper }
        phone.onDraw = {
            photo = byteArrayOf(2)
            replace(rows.first().copy(value = "Updated title"))
        }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing", """{"do":"click","id":999}""", doneDrawing))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.UNPROVEN, out.status)
        assertEquals(listOf("draw 1"), phone.did)
        assertEquals(4, brain.prompts.size)
    }

    @Test fun `large display coordinates agree for mapping and dispatch`() = runBlocking {
        val middle = 1 shl 30
        val send = Row(1, Kind.BUTTON, "Send", box = Box(middle, middle, middle + 1, middle + 1))
        val step = path(listOf(listOf(1000, 1000), listOf(500, 500), listOf(0, 0)))
        assertEquals(send, Gate.at(step, FakePhone(listOf(send)), Int.MAX_VALUE, Int.MAX_VALUE))
        val wide = send.copy(box = send.box.copy(left = Int.MIN_VALUE))
        val diagonal = path(line(1000, 1000, 0, 0))
        assertEquals(wide, Gate.at(diagonal, FakePhone(listOf(wide)), Int.MAX_VALUE, Int.MAX_VALUE))

        val phone = notesPhone()
        phone.width = Int.MAX_VALUE
        phone.height = Int.MAX_VALUE
        var drawn = emptyList<Pair<Int, Int>>()
        val paintStrokes = phone.onDraw
        phone.onDraw = {
            drawn = it.single()
            paintStrokes(this, it)
        }
        val brain = ScriptedBrain(listOf(seeCanvas, "$step\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.DONE, out.status)
        val last = Int.MAX_VALUE - 1
        assertEquals(listOf(last to last, middle to middle, 0 to 0), drawn)
    }

    @Test fun `missing or empty picture requires repair even if a row changed`() = runBlocking {
        for (missing in listOf(null, byteArrayOf())) {
            val phone = notesPhone().apply {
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
        val active = notesPhone().apply { draw(listOf(listOf(270 to 960, 810 to 960))) }
        val phone = notesPhone().apply {
            onDraw = { front = active }
            onPixels = { _, _ -> error("The old screen cannot decode the new picture") }
        }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.DONE, out.status)
        assertEquals(2, phone.pictures)
        assertEquals(1, active.pictures)
    }

    @Test fun `switch before capture leaves the new app untouched`() = runBlocking {
        val other = FakePhone(app = "Calendar", pack = "example.calendar")
        val phone = notesPhone().apply { onDraw = { front = other } }
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$doneDrawing"))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertEquals(Status.UNPROVEN, out.status)
        assertEquals(2, phone.pictures)
        assertEquals(0, other.pictures)
    }

    @Test fun `read only turn observing another app retires draw proof before a return`() = runBlocking {
        val phone = notesPhone()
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
        val phone = notesPhone(withPen = true)
        val click = """{"do":"click","id":3}"""
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$lookAgain", "$click\n$doneDrawing", unverified))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw a line")
        assertTrue("draw 1" in phone.did && "press Pen" in phone.did)
        assertEquals(Status.FAIL, out.status)
    }

    @Test fun `unchanged second draw cannot reuse the changed first picture`() = runBlocking {
        val phone = notesPhone()
        val brain = ScriptedBrain(listOf(seeCanvas, "$drawLine\n$seeCanvas", "$drawLine\n$lookAgain",
            doneDrawing, unverified))
        val out = Pilot(phone, phone, { brain }, { brain }, { true }).run("draw two lines")
        assertEquals(2, phone.did.count { it == "draw 1" })
        assertTrue(brain.prompts.any { "Nothing visibly changed on the canvas" in it })
        assertEquals(Status.FAIL, out.status)
    }

    @Test fun `ruled out blocks draw when user forbids touching`() {
        val phone = notesPhone()
        val draw = Step("do" to "draw", "strokes" to listOf(listOf(listOf(200, 500), listOf(500, 500))), "on" to "canvas")
        assertNotNull(Gate.ruledOut(draw, phone, "don't change anything"))
        assertNotNull(Gate.ruledOut(draw, phone, "don't send it"))
    }

    @Test fun `invalid draw strokes fail validation before execution`() = runBlocking {
        val phone = notesPhone()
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
