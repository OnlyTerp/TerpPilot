package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SearchSourceTest {
    private val term = "orchid"
    private val search = Row(1, Kind.FIELD, "Search")
    private val edits = listOf(
        Step("do" to "set", "id" to search.id, "value" to term),
        Step("do" to "type", "text" to term),
    )

    private fun focusedSearch() = FakePhone(listOf(search)).apply { focus = search.id }
    private fun FakePhone.known() = Seen.read(this, width, height).known()

    @Test fun `only the user's words authorize an observed search term`() {
        fun checkSource(source: String, phone: FakePhone, known: String = "") {
            val expected = Gate.Prompt(Line(Line.Key.GATE_SEARCH, term, phone.app))
            for (step in edits) {
                val case = "$source via ${step.act}"
                assertEquals(case, expected, Gate.riskPrompt(step, phone, spoken = "find it", known = known))
                assertNull(case, Gate.riskPrompt(step, phone, spoken = "find orchid", known = known))
            }
        }

        for (step in edits) {
            assertNull(step.act, Gate.riskPrompt(step, focusedSearch(), spoken = "find it"))
        }
        checkSource("label", focusedSearch().apply { rows += Row(2, Kind.TEXT, term) })
        checkSource("hint", focusedSearch().apply { rows += Row(2, Kind.FIELD, "Plant", hint = term) })
        checkSource("selection", focusedSearch().apply { selection = term })
        checkSource("dialog", focusedSearch().apply { dialog = listOf(term) })
        val earlier = FakePhone(listOf(Row(2, Kind.TEXT, term)))
        checkSource("earlier screen", focusedSearch(), known = earlier.known())
    }

    @Test fun `declining a search taken from planner facts leaves the phone untouched`() = runBlocking {
        for (step in edits) {
            val phone = focusedSearch().apply { details = term }
            val prompts = mutableListOf<String>()
            val planner = object : Brain {
                override val name = "Prepared"
                override val room = 9000
                override fun fresh() {}
                override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                    prompts += text
                    return step.toString().also(onText)
                }
            }
            val holds = mutableListOf<Event.Hold>()
            val pilot = Pilot(phone, phone, { planner }, { null }, ask = { false },
                emit = { if (it is Event.Hold) holds += it })

            val outcome = pilot.run("Use my notes")
            assertEquals(step.act, Status.DECLINED, outcome.status)
            assertTrue(step.act, term in prompts.single())
            val question = Line(Line.Key.GATE_SEARCH, term, phone.app).toString()
            assertEquals(step.act, listOf(question), holds.map { it.question })
            assertTrue(step.act, phone.did.isEmpty())
            assertEquals(step.act, listOf(search), phone.rows)
            assertTrue(step.act, phone.served.isEmpty())
        }
    }

    @Test fun `a secret row keeps its metadata and the selection out of known context`() {
        val row = Row(2, Kind.FIELD, "Private label", "Private value", hint = "Private hint",
            url = "https://example.org/private", code = "private_field")
        val phone = focusedSearch().apply { rows += row; selection = term }
        val visible = phone.known()
        phone.replace(row.copy(secret = true))
        val masked = phone.known()

        assertTrue(search.label in masked)
        for (text in listOf(row.label, row.value, row.hint, row.url, term)) {
            assertTrue(text, text in visible)
            assertFalse(text, text in masked)
        }
        assertFalse(row.code in masked)
    }
}
