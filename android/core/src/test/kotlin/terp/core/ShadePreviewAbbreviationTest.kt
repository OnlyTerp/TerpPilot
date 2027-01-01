package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class ShadePreviewAbbreviationTest {
    private fun preview(text: String): Line = runBlocking {
        val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
            title = "Notification shade"
            installed = listOf(AppInfo("Messages", "example.sms"))
            rows = listOf(
                Row(1, Kind.TEXT, "Messages", code = "app_name_text"),
                Row(2, Kind.TEXT, "Mia", code = "title"),
                Row(3, Kind.TEXT, text, code = "text"),
            )
        }
        val lines = mutableListOf<Line>()
        Shade.answer("Read my notifications", panel, Closed(MemoryStore())) {
            lines.add(it)
            it.toString()
        }
        lines.single()
    }

    private fun expected(text: String) = Line(Line.Key.SHADE_PREVIEW, "Mia", "Messages", text)

    @Test fun `keep the city name and stop after the avenue`() {
        assertEquals(expected("Meet at 123 St. Louis Ave."), preview("Meet at 123 St. Louis Ave. Park out back."))
    }

    @Test fun `keep both the title and the time`() {
        assertEquals(expected("See Dr. Patel at 3 p.m. today."), preview("See Dr. Patel at 3 p.m. today. Bring forms."))
    }

    @Test fun `keep the direction and stop after the road`() {
        assertEquals(expected("Turn onto W. Oak Rd."), preview("Turn onto W. Oak Rd. Second driveway."))
    }

    @Test fun `an exclamation still ends the preview`() {
        assertEquals(expected("On my way!"), preview("On my way! Be there in 5."))
    }

    @Test fun `an OTP beyond the first sentence and clip limit hides the entire card`() {
        val text = "Meet at St. Louis. " + "More details here. ".repeat(8) + "OTP 482913"
        assertEquals(Line(Line.Key.SHADE_CODE), preview(text))
    }
}
