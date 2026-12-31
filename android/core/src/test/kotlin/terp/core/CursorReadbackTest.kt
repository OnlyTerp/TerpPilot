package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CursorReadbackTest {
    private val next = Row(2, Kind.BUTTON, "Next")
    private val proceed = """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Second page"}]}"""
    private fun type(text: String) = """{"do":"type","text":${text.json}}"""

    private fun phone(before: String = "Mix !", marked: String? = null, edit: FakePhone.() -> Unit): FakePhone {
        val note = Row(1, Kind.FIELD, "Note", before, code = "note")
        return object : FakePhone(listOf(note, next)) {
            override fun type(text: String) {
                did += "type $text"
                edit()
            }
        }.apply {
            focus = 1
            selection = marked
            onPress = { rows += Row(3, Kind.TEXT, "Second page") }
        }
    }

    private fun FakePhone.fill(value: String) = replace(row(1)!!.copy(value = value))

    private fun pilot(phone: FakePhone, reply: String, emit: (Event) -> Unit = {}): Pilot {
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = reply.also(onText)
        }
        return Pilot(phone, phone, { brain }, { null }, { true }, emit)
    }

    private suspend fun unverified(phone: FakePhone, text: String = "tea") {
        val events = mutableListOf<Event>()
        val p = pilot(phone, type(text) + proceed) { events += it }
        val result = p.run("Fill this in")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(Line.Key.CHECK_WHAT_WRITTEN.english in result.say)
        assertFalse(result.undo)
        assertEquals(listOf(false), events.filterIsInstance<Event.Did>().filter { it.act == "type" }.map { it.ok })
        assertFalse(events.any { it is Event.Repair })
        assertEquals(Status.FAIL, p.run("undo").status)
        assertEquals(listOf("type $text"), phone.did)
    }

    @Test fun noChangeOrClipboardNoticeAloneCannotProveTyping() = runBlocking {
        unverified(phone {})
        unverified(phone { rows += Row(3, Kind.TEXT, "Copied") })
    }

    @Test fun unrelatedOrAmbiguousEditsStopBeforeNext() = runBlocking {
        unverified(phone { fill("Mix tea?") })
        unverified(phone("Mix ice!", "jam") { fill("Mix tea!") })
        unverified(phone("Mix ice!", "ice") { fill("Mix teaice!") })
        unverified(phone("aa") { fill("aaaa") }, "aa")
        unverified(phone("Mix\r\n!") { fill("Mix\ntea!") })
    }

    @Test fun theSameCompleteNonSecretFieldMustStayFocused() = runBlocking {
        for (change in listOf<FakePhone.() -> Unit>(
            { focus = null }, { key++ }, { partial = true }, { rows = rows + row(1)!! },
            { onRead = { locked = true } }, { closed = "Private." },
            { replace(row(1)!!.copy(secret = true)) }, { replace(row(1)!!.copy(kind = Kind.AREA)) },
            { replace(row(1)!!.copy(label = "Other")) }, { replace(row(1)!!.copy(code = "other")) },
        )) unverified(phone { fill("Mix tea!"); change() })
    }

    @Test fun aFailedCallOrReadCannotTriggerAnotherAttempt() = runBlocking {
        unverified(phone { throw Trouble("Cannot type") })
        unverified(phone { throw Unsure("Delivery unknown") })
        unverified(phone { onRead = { throw Trouble("Cannot read") } })
    }

    @Test fun aMatchingPreviewCannotHideAnUnrelatedEditInTheRestOfTheField() = runBlocking {
        val phone = object : FakePhone(listOf(Row(1, Kind.FIELD, "Note", "Mix !"), next)) {
            override fun type(text: String) {
                did += "type $text"
                replace(row(1)!!.copy(value = "Mix tea!"))
            }
            override fun whole(row: Row) = row.value + if (did.isEmpty()) " Original" else " Modified"
        }
        phone.focus = 1
        unverified(phone)
    }

    private suspend fun continued(phone: FakePhone, expected: String, text: String = "tea") {
        val successes = mutableListOf<String?>()
        val p = pilot(phone, type(text) + proceed) {
            if (it is Event.Did && it.act == "type" && it.ok) successes += phone.row(1)?.value
        }
        assertEquals(Status.DONE, p.run("Fill this in").status)
        assertEquals(listOf(expected), successes)
        assertEquals(listOf("type $text", "press Next"), phone.did)
    }

    @Test fun delayedMiddleInsertionIsReadBeforeSuccessAndNext() = runBlocking {
        val phone = phone(marked = "") {
            var polls = 0
            onRead = { if (++polls == 3) fill("Mix tea!") }
        }
        continued(phone, "Mix tea!")
    }

    @Test fun theVisibleSelectionCanBeReplacedWithoutChangingEitherEnd() = runBlocking {
        continued(phone("ice and ice!", "ice") { fill("ice and tea!"); selection = null }, "ice and tea!")
        continued(phone("🍵\r\n !", " ") { fill("🍵\r\ntea!") }, "🍵\r\ntea!")
    }

    @Test fun uncertainTypingSealsAnEarlierEdit() = runBlocking {
        val phone = phone {}
        val p = pilot(phone, """{"do":"set","id":1,"value":"Try !"}""" + type("tea") + proceed)
        val result = p.run("Fill this in")
        assertEquals(Status.UNPROVEN, result.status)
        assertFalse(result.undo)
        assertEquals(Status.FAIL, p.run("undo").status)
        assertEquals(listOf("set Note", "type tea"), phone.did)
    }

    @Test fun undoUsesTheVerifiedValueAndNeverOverwritesALaterEdit() = runBlocking {
        for (changed in listOf(false, true)) {
            val phone = phone("Mix ice!", "ice") {
                fill("Mix tea!")
                selection = null
                rows += Row(3, Kind.TEXT, "Draft updated")
            }
            val p = pilot(phone, type("tea") + """{"do":"done","expect":[{"shows":"Draft updated"}]}""") {
                if (changed && it is Event.Did && it.act == "type" && it.ok) phone.fill("Manual edit")
            }
            val result = p.run("Fill this in")
            assertEquals(Status.DONE, result.status)
            assertTrue(result.undo)
            assertEquals(if (changed) Status.FAIL else Status.DONE, p.run("undo").status)
            assertEquals(if (changed) "Manual edit" else "Mix ice!", phone.row(1)?.value)
        }
    }
}
