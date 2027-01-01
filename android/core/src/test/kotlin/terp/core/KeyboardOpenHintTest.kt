package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class KeyboardOpenHintTest {
    private val see = """{"do":"see"}"""
    private val close = """{"do":"key","keys":"close keyboard"}"""
    private val fail = """{"do":"fail","say":"I could not get a picture."}"""
    private val goal = "Uncover the bottom of the note"

    private class Planner(vararg val replies: String, override val sees: Boolean = true) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()
        val pictures = mutableListOf<ByteArray?>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            pictures += picture
            return replies[asked.lastIndex].also(onText)
        }
        override fun fresh() {}
    }

    @Test fun `after a failed picture the planner can close the keyboard and see again`() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Note"))).apply {
            keyboardOpen = true
            onKey = {
                if (it == PhoneKey.CLOSE_KEYBOARD) {
                    keyboardOpen = false
                    rows += Row(2, Kind.TEXT, "Last line")
                    photo = byteArrayOf(9, 7)
                }
            }
        }
        val done = """{"do":"done","expect":[{"shows":"Last line"}],"say":"The last line is visible."}"""
        val planner = Planner(see, close + see, done)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("key close keyboard"), phone.did)
        assertEquals(2, phone.pictures)
        assertEquals(3, planner.asked.size)
        assertFalse("keyboard" in planner.asked[0])
        assertTrue(planner.asked[1].endsWith("\nA picture is unavailable while the keyboard is open. Use $close then $see."))
        assertFalse("A picture is unavailable" in planner.asked[2])
        assertNull(planner.pictures[0])
        assertNull(planner.pictures[1])
        assertArrayEquals(byteArrayOf(9, 7), planner.pictures[2])
    }

    private suspend fun checkUnavailable(phone: FakePhone, attempts: Int, sees: Boolean = true, closed: Closed? = null, exact: Boolean = false) {
        val planner = Planner(see, fail, sees = sees)
        Pilot(phone, phone, { planner }, { null }, { false }, closed = closed).run(goal)
        assertEquals(2, planner.asked.size)
        if (exact) {
            assertTrue(planner.asked.last().endsWith("\nA picture is unavailable."))
        } else {
            assertTrue(planner.asked.last().substringAfterLast('\n').startsWith("A picture is unavailable"))
        }
        assertTrue(planner.asked.none { "keyboard" in it })
        assertTrue(planner.pictures.all { it == null })
        assertEquals(attempts, phone.pictures)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `a failed picture with the keyboard closed gets the ordinary message`() = runBlocking {
        checkUnavailable(FakePhone(), attempts = 1, exact = true)
    }

    @Test fun `a text only model learns nothing about the keyboard`() = runBlocking {
        checkUnavailable(FakePhone().apply { keyboardOpen = true }, attempts = 0, sees = false)
    }

    @Test fun `a screen that gains a password field during a failed capture gets no hint`() = runBlocking {
        val phone = object : FakePhone() {
            override suspend fun picture(keep: Boolean): ByteArray? {
                rows = listOf(Row(1, Kind.FIELD, "Password", secret = true))
                return super.picture(keep)
            }
        }.apply { keyboardOpen = true }
        checkUnavailable(phone, attempts = 1, exact = true)
    }

    @Test fun `secret masked and partial screens withhold both the picture and the hint`() = runBlocking {
        val secret = FakePhone(listOf(Row(1, Kind.FIELD, "Password", secret = true)))
        val masked = FakePhone(listOf(Row(1, Kind.TEXT, "Verification code 123456")))
        val incomplete = FakePhone().apply { partial = true }
        for (phone in listOf(secret, masked, incomplete)) {
            phone.keyboardOpen = true
            checkUnavailable(phone, attempts = 0)
        }
    }

    @Test fun `a hidden notification also withholds the hint`() = runBlocking {
        val closed = Closed(MemoryStore()).apply { add(Closed.Shut("Messages", "example.sms")) }
        val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
            installed = listOf(AppInfo("Messages", "example.sms"))
            rows = listOf(Row(1, Kind.TEXT, "Messages", code = "app_name_text"))
            keyboardOpen = true
        }
        checkUnavailable(panel, attempts = 0, closed = closed)
    }
}
