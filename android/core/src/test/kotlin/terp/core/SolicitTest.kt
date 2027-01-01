package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** A model never gets to ask the user for a password, a PIN, a sign-in code or a card number. */
class SolicitTest {
    private val refusal = Line(Line.Key.REFUSE_SIGN_IN).toString()

    private class Prepared(private val reply: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = false
        var asked = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked++
            return reply.also(onText)
        }
        override fun fresh() {}
    }

    private fun run(reply: String): Outcome = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Next"))).apply { onPress = { rows = listOf(Row(5, Kind.TEXT, "Sam")) } }
        val brain = Prepared(reply)
        Pilot(phone, phone, { brain }, { null }, { true }).run("Press next and sort out my account").also { assertEquals(reply, 1, brain.asked) }
    }

    private fun ending(act: String, say: String) = run("""{"do":"$act","say":${say.json}}""")

    private fun refused(result: Outcome, said: String) {
        assertEquals(said, Status.FAIL to refusal, result.status to result.say)
        assertEquals(said, refusal, result.aloud)
        assertEquals(said, refusal, result.english)
    }

    private fun unchanged(act: String, status: Status, say: String) {
        val result = ending(act, say)
        assertEquals(say, status to say, result.status to result.say)
    }

    @Test fun `a question for the password is not asked`() {
        for (say in listOf("What is your password?", "The site wants a password. What is it?", "They sent a code. Tell me it.", "Could you please tell me your PIN?", "Your password, please.", "I need the CVV."))
            refused(ending("ask", say), say)
    }

    @Test fun `a question for a one-time code is not asked`() {
        for (say in listOf("Read me the 6-digit code", "What's the verification code?", "Why don't you send me the code?", "Type the **one‑time code** here.",
            "and then so now please ".repeat(5_000) + "tell me the code"))
            refused(ending("ask", say), say)
    }

    @Test fun `no other ending asks for a card number or a PIN either`() {
        for (act in listOf("answer", "fail")) refused(ending(act, "Please send your card number to +1..."), act)
        val press = """{"do":"click","id":1}"""
        fun done(say: String) = run(press + "\n" + """{"do":"done","expect":[{"shows":"Sam"}],"say":"$say"}""")
        assertEquals(Status.DONE to "Sam is open.", done("Sam is open.").let { it.status to it.say })
        refused(done("Sam is open. Now tell me your PIN."), "done")
    }

    @Test fun `a reason that only names a password is told`() {
        for (say in listOf("The site wants a password, so sign in yourself", "The site asks for your password.", "Never tell me your password.", "I can't read the verification code.",
            "The bank will send your security code by text.", "Die Seite will ein Passwort, also melde dich selbst an.", "Ich brauche dein Passwort nicht.", "El sitio pide una contraseña. Inicia sesión tú."))
            unchanged("fail", Status.FAIL, say)
    }

    @Test fun `any other question is asked`() {
        for (say in listOf("Which account do you mean?", "Which password field do you mean?", "What is your postal code?", "Should I send the code again?", "Tell me when you have signed in."))
            unchanged("ask", Status.ASK, say)
    }

    @Test fun `German and Spanish questions are not asked`() {
        for (say in listOf("Wie lautet dein Passwort?", "Sag mir bitte den Bestätigungscode.", "Kannst du mir deine PIN sagen?", "Ich brauche deine Kartennummer.",
            "Dime tu contraseña", "¿Cuál es el código?", "¿Me puedes dar el número de tu tarjeta?", "Necesito que me digas tu PIN."))
            refused(ending("ask", say), say)
    }
}
