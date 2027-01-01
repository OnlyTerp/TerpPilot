package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CursorTypeLiveTitleTest {
    private val next = Row(2, Kind.BUTTON, "Next")
    private val proceed = """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Second page"}]}"""
    private fun type(text: String) = """{"do":"type","text":${text.json}}"""

    private fun phone(before: String = "Mix !", marked: String? = null, edit: FakePhone.() -> Unit): FakePhone {
        val search = Row(1, Kind.FIELD, "Search", before, code = "search_box")
        return object : FakePhone(listOf(search, next), app = "Browser", pack = "example.browser") {
            override fun type(text: String) {
                did += "type $text"
                edit()
            }
        }.apply {
            title = "Search"
            url = "https://example.com/search?q=Mix"
            isBrowser = true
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
        assertEquals(listOf("type $text"), phone.did)
    }

    @Test fun liveTitleChangeDuringTypingSucceeds() = runBlocking {
        val events = mutableListOf<Event>()
        val phone = phone {
            fill("Mix tea!")
            title = "Search: Mix tea!"
        }
        val p = pilot(phone, type("tea") + """{"do":"done","expect":[{"shows":"Mix tea!"}]}""") { events += it }
        val result = p.run("Fill this in")
        assertEquals(Status.DONE, result.status)
        assertTrue(result.undo)
        assertEquals(listOf(true), events.filterIsInstance<Event.Did>().filter { it.act == "type" }.map { it.ok })
        assertEquals("Search: Mix tea!", phone.title)
        assertEquals("Mix tea!", phone.row(1)?.value)
    }

    @Test fun liveUrlChangeDuringTypingSucceeds() = runBlocking {
        val events = mutableListOf<Event>()
        val phone = phone {
            fill("Mix tea!")
            url = "https://example.com/search?q=Mix+tea"
        }
        val p = pilot(phone, type("tea") + """{"do":"done","expect":[{"shows":"Mix tea!"},{"address":"Mix+tea"}]}""") { events += it }
        val result = p.run("Fill this in")
        assertEquals(Status.DONE, result.status)
        assertTrue(result.undo)
        assertEquals(listOf(true), events.filterIsInstance<Event.Did>().filter { it.act == "type" }.map { it.ok })
        assertEquals("https://example.com/search?q=Mix+tea", phone.url)
    }

    @Test fun changedPackAppDialogOrKeyStillFailsWithCheckWhatWritten() = runBlocking {
        for (change in listOf<FakePhone.() -> Unit>(
            { pack = "example.other" },
            { app = "Other" },
            { dialog = listOf("Notice") },
            { key++ },
        )) unverified(phone { fill("Mix tea!"); title = "Search: Mix tea!"; change() })
    }

    @Test fun changedFocusPartialLockedOrSecretStillFailsWithCheckWhatWritten() = runBlocking {
        for (change in listOf<FakePhone.() -> Unit>(
            { focus = null },
            { focus = 2 },
            { partial = true },
            { onRead = { locked = true } },
            { replace(row(1)!!.copy(secret = true)) },
        )) unverified(phone { fill("Mix tea!"); title = "Search: Mix tea!"; change() })
    }

    @Test fun changedLabelCodeKindOrDuplicateRowIdStillFailsWithCheckWhatWritten() = runBlocking {
        for (change in listOf<FakePhone.() -> Unit>(
            { replace(row(1)!!.copy(label = "Other")) },
            { replace(row(1)!!.copy(code = "other")) },
            { replace(row(1)!!.copy(kind = Kind.AREA)) },
            { rows = rows + row(1)!! },
        )) unverified(phone { fill("Mix tea!"); title = "Search: Mix tea!"; change() })
    }

    @Test fun unrelatedOrAmbiguousEditWithLiveTitleChangeStillFailsCursorEdit() = runBlocking {
        unverified(phone("Mix !") {
            fill("Mix tea?")
            title = "Search: Mix tea?"
        })
        unverified(phone("aa") {
            fill("aaaa")
            title = "Search: aaaa"
        }, "aa")
    }
}
