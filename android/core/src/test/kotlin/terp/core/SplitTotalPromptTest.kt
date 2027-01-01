package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Part.TOTAL
import terp.core.Event.Hold.Action

class SplitTotalPromptTest {
    private val step = Step("do" to "click", "id" to 1)
    private val total = Row(2, Kind.TEXT, "Total", "USD 24.50")

    private fun shop(vararg rows: Row, button: String = "Place order") =
        FakePhone(rows.toList() + Row(1, Kind.BUTTON, button), "Shop", "example.shop")

    private fun review(phone: FakePhone): Pair<Asked, String> {
        val page = Seen.read(phone, phone.width, phone.height)
        val asked = Facts.read(step, page, page.row(1))!!
        val prompt = Gate.riskPrompt(step, phone)
        assertNotNull(prompt)
        return asked to prompt!!.checked(asked).render(Line::toString)
    }

    private fun holds(phone: FakePhone, change: Row? = null): List<Event.Hold> = runBlocking {
        val brain = object : Brain {
            override val name = "Stub"
            override val room = 9000
            private var reply = step.toString()
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) =
                reply.also { reply = "" }.also(onText)
        }
        val seen = mutableListOf<Event.Hold>()
        withTimeout(4000) {
            Pilot(phone, phone, { brain }, { null }, {
                seen += it
                if (seen.size == 1 && change != null) phone.replace(change)
                seen.size == 1
            }).run("do it")
        }
        seen
    }

    @Test fun `the card shows the original amount alongside its label`() {
        val (asked, question) = review(shop(total))
        assertEquals("24.50 USD", asked.total.toString())
        assertTrue(asked.yes)
        assertTrue("Total USD 24.50" in question)
        assertTrue("合計 1,200円" in review(shop(total.copy(label = "合計", value = "1,200円"))).second)
    }

    @Test fun `the dialog and total row appear only once`() {
        val phone = shop(total).apply { dialog = listOf("Total USD 24.50") }
        assertEquals(1, review(phone).second.lines().count { it == "Total USD 24.50" })
    }

    @Test fun `conflicting prices stay visible on a manual card`() {
        val phone = shop(total, total.copy(id = 3, value = "USD 26"))
        val (asked, question) = review(phone)
        assertEquals(setOf(TOTAL), asked.unknown)
        assertFalse(asked.yes)
        assertTrue("Total USD 24.50" in question && "Total USD 26" in question)
        assertEquals(Action.NONE, holds(phone).single().action)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `secret and unrelated values do not supply a missing total`() {
        val (asked, question) = review(shop(total.copy(secret = true), Row(3, Kind.TEXT, "Room", "204")))
        assertEquals(setOf(TOTAL), asked.unknown)
        assertFalse("24.50" in question || "204" in question)
    }

    @Test fun `only priced total lines on checkout cards get the extra detail`() {
        assertFalse("24.50" in review(shop(total, button = "Delete")).second)
        val inline = Row(3, Kind.TEXT, "Total USD 24.50")
        assertTrue("Total USD 24.50" in review(shop(total, inline, button = "Delete")).second)
        for (label in listOf("Subtotal", "Room", "Total before tax"))
            assertFalse(label, "24.50" in review(shop(total.copy(label = label))).second)
        assertFalse("204" in review(shop(total.copy(value = "204"))).second)
    }

    @Test fun `a split amount cannot expose a secret or masked code`() {
        assertFalse("24.50" in review(shop(total.copy(value = "USD 24.50 password"))).second)
        val phone = shop(total.copy(value = "USD 482913"), Row(3, Kind.TEXT, "Login code"), Row(4, Kind.TEXT, "G-482913"))
        assertTrue(Describe.list(Seen.read(phone, phone.width, phone.height), "", 20000).masked)
        assertFalse("482913" in review(phone).second)
    }

    @Test fun `a changed value needs a fresh decision before pressing the button`() {
        val phone = shop(total)
        val holds = holds(phone, total.copy(value = "USD 26"))
        assertEquals(listOf(false, true), holds.map { it.again })
        assertTrue("USD 24.50" in holds.first().question)
        assertTrue("USD 26" in holds.last().question)
        assertFalse("24.50" in holds.last().question)
        assertTrue(phone.did.isEmpty())
    }
}
