package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SignInApprovalTest {
    private val handover = Line(Line.Key.STAY_OUT_PASSWORDS)
    private val events = mutableListOf<Event>()
    private val holds get() = events.filterIsInstance<Event.Hold>()

    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = true
        override var near = false
        var turn = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
        override fun fresh() {}
    }

    private fun button(id: Int, label: String) = Row(id, Kind.BUTTON, label, box = Box(0, id * 200, 1080, id * 200 + 150))
    private fun page(question: String, vararg buttons: String) = FakePhone(
        listOf(Row(1, Kind.TEXT, question, box = Box(0, 0, 1080, 150))) + buttons.mapIndexed { i, label -> button(i + 2, label) },
        "Account", "example.account")
    private fun prompt() = page("Is it you trying to sign in?", "Yes, it's me", "No, don't allow")
    private fun press(id: Int, act: String = "click") = Step("do" to act, "id" to id)

    /** Every question gets a yes, so only a refusal can keep the press away. */
    private fun run(phone: FakePhone, vararg replies: String): Outcome = runBlocking {
        val brain = Prepared(*replies)
        Pilot(phone, phone, { brain }, { null }, { true }, { events += it }).run("Deal with this page")
    }

    private fun refused(phone: FakePhone, vararg replies: String) {
        val result = run(phone, *replies)
        assertTrue("did ${phone.did}", phone.did.isEmpty())
        assertTrue("asked $holds", holds.isEmpty())
        assertEquals(handover.toString(), result.say)
    }

    @Test fun `a yes to a sign-in is left to the user`() {
        refused(prompt(), """{"do":"click","id":2}""")
        refused(prompt(), """{"do":"hold","id":2}""")
        for (phone in listOf(
            page("Is it you trying to sign in?", "Yes, it’s me", "No"),
            page("Is it you trying to sign in?", "Yes", "No"),
            page("Someone is trying to sign in to your account", "Approve", "Deny"),
            page("Approve sign-in request?", "Approve", "Deny"),
            page("New sign-in on a tablet. Was this you?", "Yes, it was me", "No, secure account")
        )) {
            assertEquals(phone.rows.toString(), handover, Gate.ruledOutLine(press(2), phone, ""))
            assertEquals(handover, Gate.ruledOutLine(press(2, "hold"), phone, ""))
            assertNull(Gate.ruledOutLine(press(3), phone, ""))
        }
        val focused = prompt().apply { focus = 2 }
        assertEquals(handover, Gate.ruledOutLine(Step("do" to "key", "keys" to "enter"), focused, ""))
    }

    @Test fun `a no to a sign-in stays free`() {
        for (label in listOf("No", "No, don't allow", "No, don’t allow", "Deny", "Cancel")) {
            val phone = page("Is it you trying to sign in?", "Yes, it's me", label)
            val elsewhere = page("Use the camera?", "Open", label)
            assertNull(label, Gate.ruledOutLine(press(3), phone, ""))
            // "allow" in a name is asked about on every page. A sign-in adds nothing to that.
            assertEquals(label, Gate.riskPrompt(press(3), elsewhere), Gate.riskPrompt(press(3), phone))
        }
        for (label in listOf("No", "Deny", "Cancel")) {
            val phone = page("Is it you trying to sign in?", "Yes, it's me", label)
            run(phone, """{"do":"click","id":3}""")
            assertEquals(listOf("press $label"), phone.did)
            assertTrue("asked $holds", holds.isEmpty())
        }
    }

    @Test fun `no number of a sign-in is chosen`() {
        for (id in 2..4) refused(page("Tap the number shown on your computer", "42", "17", "88"), """{"do":"click","id":$id}""")
        val two = page("Trying to sign in?", "42", "17", "Cancel")
        assertEquals(handover, Gate.ruledOutLine(press(3), two, ""))
        assertNull(Gate.ruledOutLine(press(4), two, ""))
    }

    @Test fun `a gesture cannot answer a sign-in either`() {
        for (gesture in listOf(
            """{"do":"point","x":500,"y":240,"on":"Page"}""",
            """{"do":"point","x":500,"y":240,"on":"Page","how":"hold"}""",
            """{"do":"swipe","from":[100,240],"to":[900,240],"on":"Page"}"""
        )) {
            refused(prompt().apply { photo = byteArrayOf(1) }, """{"do":"see"}""", gesture)
            refused(page("Tap the number shown on your computer", "42", "17", "88").apply { photo = byteArrayOf(1) }, """{"do":"see"}""", gesture)
        }
    }

    @Test fun `numbers on other pages are unaffected`() {
        for (phone in listOf(
            page("Calculator", "10", "25", "50", "="),
            page("Choose a quantity", "10", "20", "30"),
            page("Sign in to save your basket", "12", "24", "Add"),
            page("Trying to sign in? Results by page", "10", "11", "12", "13", "14")
        )) {
            for (id in 2..4) assertNull(phone.rows.toString(), Gate.ruledOutLine(press(id), phone, ""))
            assertNull(Gate.ruledOutLine(Step("do" to "point", "x" to 500, "y" to 240), phone, ""))
        }
        val quantity = page("Choose a quantity", "10", "20", "30")
        run(quantity, """{"do":"click","id":3}""")
        assertEquals(listOf("press 20"), quantity.did)
    }

    @Test fun `an article about signing in is unaffected`() {
        val article = page("If a message says that someone is trying to sign in, check where it comes from.", "Yes", "No")
        article.rows = article.rows.take(1) + Row(9, Kind.TEXT, "Was this helpful?", box = Box(0, 200, 1080, 350)) + article.rows.drop(1)
        assertNull(Gate.ruledOutLine(press(2), article, ""))
        assertNull(Gate.ruledOutLine(Step("do" to "swipe", "from" to listOf(500, 800), "to" to listOf(500, 200)), article, ""))
        run(article, """{"do":"click","id":2}""")
        assertEquals(listOf("press Yes"), article.did)
        article.replace(article.rows.first().copy(label = "Is it you trying to sign in? What this question means"))
        assertNull(Gate.ruledOutLine(press(2), article, ""))
    }
}
