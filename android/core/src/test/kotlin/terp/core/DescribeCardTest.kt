package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class DescribeCardTest {
    private val card = "4111 1111 1111 1111"
    private val masked = "(hidden number ending in 1111)"

    private fun page(vararg rows: Row, title: String = "Wallet", selection: String? = null, dialog: List<String>? = null) =
        Seen.read(FakePhone(rows.toList(), "Wallet").also { it.title = title; it.dialog = dialog }, 1080, 1920).copy(selection = selection)
    private fun listed(vararg rows: Row) = Describe.list(page(*rows), "", 20_000)

    private class Planner(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = true
        val asked = mutableListOf<String>()
        val pictures = mutableListOf<ByteArray?>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            pictures += picture
            return replies[asked.lastIndex].also(onText)
        }
        override fun fresh() {}
    }

    @Test fun `a card number keeps only its last four digits`() {
        val list = listed(Row(1, Kind.TEXT, "Visa $card"))
        assertTrue(list.text, "\"Visa $masked\"" in list.text)
        assertTrue(list.masked)
        for ((text, shown) in listOf("4111111111111111" to masked, "4111-1111-1111-1111" to masked, "4111\u00a01111\u200b 1111 1111" to masked,
            "3782 822463 10005" to "(hidden number ending in 0005)", "Card $card, 12/28" to "Card $masked, 12/28",
            "$card 12/28" to "$masked 12/28", "$card 123" to "$masked (hidden code)", "$card 5500 0000 0000 0004" to "$masked (hidden number ending in 0004)"))
            assertEquals(text, shown, Describe.hideCards(text))

        // Every part of the screen that the model gets, and a part of the number that somebody marked.
        val full = page(Row(1, Kind.FIELD, "Number", card), Row(2, Kind.FIELD, "Other", hint = card), title = card, selection = "4111 1111", dialog = listOf("Pay with $card"))
        val text = Describe.list(full, "", 20_000).text
        assertFalse(text, "4111" in text)
        assertEquals(text, 4, Regex(Regex.escape(masked)).findAll(text).count())
        assertEquals("Pay with $masked", Describe.complaint(full.copy(dialog = null), full))
        // Such a page is never sent as a short update.
        val before = listed(*Array(40) { Row(it + 1, Kind.BUTTON, "Open") }).text
        assertNull(Describe.changes(before, "$before\n[41] text \"$masked\""))
    }

    @Test fun `a security code is hidden in its box and beside its name`() {
        for (name in listOf("CVV", "CVC2", "CID", "Security code", "CVV/CVC (3 digits)")) for (code in listOf("123", "9876"))
            for (rows in listOf(listOf(Row(1, Kind.FIELD, name, code)), listOf(Row(1, Kind.FIELD, "", code, hint = name)),
                listOf(Row(1, Kind.TEXT, name), Row(2, Kind.FIELD, "", code)), listOf(Row(1, Kind.TEXT, name), Row(2, Kind.TEXT, code)),
                listOf(Row(1, Kind.TEXT, name), Row(2, Kind.BUTTON, "Show"), Row(3, Kind.TEXT, code)),
                listOf(Row(1, Kind.TEXT, code), Row(2, Kind.TEXT, name)), listOf(Row(1, Kind.TEXT, "$name: $code")))) {
                val list = listed(*rows.toTypedArray())
                assertFalse("$name: ${list.text}", code in list.text)
                assertTrue("$name: ${list.text}", "(hidden code)" in list.text && list.masked)
            }
        assertEquals("(hidden code) is your CVV", Describe.hideCards("123 is your CVV"))
        val marked = Describe.list(page(Row(1, Kind.FIELD, "CVV", "123"), selection = "123", dialog = listOf("CVV", "123")), "", 20_000).text
        assertFalse(marked, "123" in marked)
        // An empty box gives nothing away, and the number behind another name is no security code.
        val other = listed(Row(1, Kind.FIELD, "CVV", hint = "3 digits"), Row(2, Kind.FIELD, "Amount", "150"), Row(3, Kind.TEXT, "Room 404"))
        assertTrue(other.text, "150" in other.text && "404" in other.text)
        assertFalse(other.masked)
    }

    @Test fun `no picture goes out while a card number or security code is on the screen`() = runBlocking {
        val see = """{"do":"see"}"""
        val fail = """{"do":"fail","say":"I could not find it."}"""
        for ((row, private) in listOf(Row(1, Kind.TEXT, "Visa $card") to true, Row(1, Kind.FIELD, "CVV", "123") to true, Row(1, Kind.TEXT, "Visa •••• 1234") to false)) {
            val phone = FakePhone(listOf(row), "Wallet").apply { photo = byteArrayOf(9, 7) }
            assertEquals(private, Describe.list(Seen.read(phone, 1080, 1920), "", 9000).masked)
            val planner = Planner(see, fail)
            Pilot(phone, phone, { planner }, { null }, { false }).run("Uncover the bottom of the note")
            assertEquals(2, planner.asked.size)
            assertEquals(if (private) 0 else 1, phone.pictures)
            assertEquals(!private, planner.pictures.last() != null)
            assertTrue(planner.asked.none { card in it })
        }
        // What was pressed is told to the model again in the next turn.
        val phone = FakePhone(listOf(Row(1, Kind.TAB, "Card $card")), "Wallet")
        val planner = Planner("""{"do":"click","id":1}{"do":"look"}""", fail)
        Pilot(phone, phone, { planner }, { null }, { true }).run("Uncover the bottom of the note")
        assertEquals(listOf("press Card $card"), phone.did)
        assertTrue(planner.asked.last(), "Already performed" in planner.asked.last())
        assertTrue(planner.asked.none { card in it })
    }

    @Test fun `an order or tracking number that is no card stays as it is`() {
        for (text in listOf("Order 4111 1111 1111 1112", "Order 1234567890123456", "Tracking 9400 1000 0000 0000 0000 00", "Parcel 12345678901234567890",
            "Call 0412 345 678", "0000 0000 0000 0000", "Invoice 4111 1111")) {
            val list = listed(Row(1, Kind.TEXT, text), Row(2, Kind.FIELD, "Number", text))
            assertEquals(text, 2, Regex(Regex.escape(text)).findAll(list.text).count())
            assertFalse(text, list.masked)
        }
    }

    @Test fun `a card that the app has already masked stays readable`() {
        for (text in listOf("Visa •••• 1234", "Visa **** 1234", "Enter the CVV for Visa •••• 1234")) {
            val list = listed(Row(1, Kind.TEXT, text), Row(2, Kind.FIELD, "CVV"))
            assertTrue(list.text, text in list.text)
            assertFalse(text, list.masked)
        }
    }

    @Test fun `what the user says reaches the model unchanged`() = runBlocking {
        val goal = "Uncover the note about card $card with CVV 123"
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Visa $card")), "Wallet")
        val planner = Planner("""{"do":"fail","say":"I could not find it."}""")
        Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        val asked = planner.asked.single()
        assertTrue(asked, "Goal ${goal.json}" in asked)
        assertTrue(asked, "\"Visa $masked\"" in asked)
    }
}
