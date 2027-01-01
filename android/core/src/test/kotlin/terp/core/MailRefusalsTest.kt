package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailRefusalsTest {
    private val no = Line(Line.Key.RULED_OUT_CHANGE)
    private fun press(name: String, said: String, kind: Kind = Kind.BUTTON, act: String = "click", title: String = "Mail") =
        Gate.ruledOutLine(Step("do" to act, "id" to 1), FakePhone(listOf(Row(1, kind, name)), "Mail", "example.mail").apply { this.title = title }, said)
    private fun touch(act: String, on: String, said: String) =
        Gate.ruledOutLine(Step("do" to act, "on" to on), FakePhone(app = "Mail", pack = "example.mail"), said)

    @Test fun eachRefusalRulesOutItsButton() {
        for ((said, names) in listOf(
            "don't report it" to listOf("Report spam", "Report", "Block & report", "Mark as junk", "Report phishing"),
            "don't mark it as spam" to listOf("Mark as spam", "Report spam", "Spam"),
            "don't unsubscribe me" to listOf("Unsubscribe", "Click here to unsubscribe"),
            "don't move it to spam" to listOf("Move to spam", "Move to", "Report spam"),
        )) for (name in names) {
            for (act in listOf("click", "hold")) assertEquals("$said / $act $name", no, press(name, said, act = act))
            for (act in listOf("point", "swipe")) assertEquals("$said / $act $name", no, touch(act, name, said))
        }
        // The folders behind "Move to", and the way out of them.
        assertEquals(no, press("Work", "don't move it", Kind.ROW, title = "Move to"))
        assertNull(press("Cancel", "don't move it", title = "Move to"))
        assertNull(press("Work", "don't move it", Kind.ROW))
        assertNull(press("Mark as not spam", "don't mark it as spam"))
        for (said in listOf("don't block, move or report it", "don't delete or report it", "never report it", "read it without reporting it"))
            assertEquals(said, no, press("Report spam", said))
    }

    @Test fun refusingToBlockSomebodyRulesOutBlockSender() {
        assertEquals(no, press("Block sender", "don't block Tom"))
        assertNull(press("Unblock sender", "don't block Tom"))
        assertNull(press("Block sender", "don't move it, just block Tom"))
    }

    @Test fun onlyTheRefusedHalfIsRuledOut() {
        val said = "don't unsubscribe, just archive it"
        assertNull(press("Archive", said))
        assertEquals(no, press("Unsubscribe", said))
    }

    @Test fun notForgettingItMeansDoingIt() {
        for (said in listOf("don't forget to report it", "don't hesitate to report it", "why don't you report it", "don't leave without reporting it"))
            assertNull(said, press("Report spam", said))
        assertEquals(no, press("Report spam", "don't worry about reporting it"))
    }

    @Test fun theSpamFolderStillOpens() {
        val said = "check my spam but don't report anything"
        for (kind in listOf(Kind.ROW, Kind.TAB, Kind.BUTTON)) assertNull("$kind", press("Spam", said, kind))
        assertNull(touch("point", "Spam", said))
        assertEquals(no, press("Report spam", said))
    }

    @Test fun aPageAboutReportsIsNoReport() {
        assertNull(press("Report history", "don't report it"))
        assertNull(press("Report history", "don't report it", Kind.ROW))
    }
}
