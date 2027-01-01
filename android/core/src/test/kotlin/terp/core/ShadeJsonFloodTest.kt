package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class ShadeJsonFloodTest {
    private fun card(title: String, body: String, age: String = "now") = listOf(
        Row(1, Kind.TEXT, "Messages", code = "app_name_text"),
        Row(2, Kind.TEXT, age, code = "time"),
        Row(3, Kind.TEXT, title, code = "title"),
        Row(4, Kind.TEXT, body, code = "text"),
    )

    private fun read(rows: List<Row>): List<Line> = runBlocking {
        val phone = FakePhone(rows, "System UI", "com.android.systemui").apply {
            title = "Notification shade"
            installed = listOf(AppInfo("Messages", "example.sms"))
        }
        val lines = mutableListOf<Line>()
        val answer = Shade.answer("Read my notifications", phone, Closed(MemoryStore())) {
            lines.add(it)
            it.toString()
        }
        assertEquals(Status.ANSWER, answer?.status)
        lines
    }

    @Test fun `a JSON object leaves only the title and app`() {
        val lines = read(card("OpenClaw", """{"finding":"open","count":3}"""))
        assertEquals(listOf(Line(Line.Key.SHADE_TITLE, "OpenClaw", "Messages")), lines)
    }

    @Test fun `a JSON array leaves out the raw body`() {
        val lines = read(card("OpenClaw", """[{"id":1,"ok":true}]"""))
        assertEquals(listOf(Line(Line.Key.SHADE_TITLE, "OpenClaw", "Messages")), lines)
    }

    @Test fun `only the newest duplicate counts toward the five previews and the remainder`() {
        val flood = (6 downTo 1).flatMap { card("OpenClaw", "Batch ready", "${it}m") }
        val others = listOf("Sam", "Kim", "Lee").flatMapIndexed { index, title ->
            card(title, "Hello", "${index + 2}m")
        }
        val lines = read(flood + others + card("Maya", "On my way", "7m") + card("Jo", "Later", "8m"))
        assertEquals(listOf(
            Line(Line.Key.SHADE_PREVIEW, "OpenClaw", "Messages", "Batch ready."),
            Line(Line.Key.SHADE_PREVIEW, "Sam", "Messages", "Hello."),
            Line(Line.Key.SHADE_PREVIEW, "Kim", "Messages", "Hello."),
            Line(Line.Key.SHADE_PREVIEW, "Lee", "Messages", "Hello."),
            Line(Line.Key.SHADE_PREVIEW, "Maya", "Messages", "On my way."),
            Line(Line.Key.SHADE_MORE, 1),
        ), lines)
    }

    @Test fun `verification in JSON still masks the whole notification`() {
        val lines = read(card("OpenClaw", """{"verification":"482913"}"""))
        assertEquals(listOf(Line(Line.Key.SHADE_CODE)), lines)
    }

    @Test fun `ordinary prose keeps its punctuation`() {
        val body = "Meet at 5 (bring charger)."
        assertEquals(listOf(Line(Line.Key.SHADE_PREVIEW, "Maya", "Messages", body)), read(card("Maya", body)))
    }
}
