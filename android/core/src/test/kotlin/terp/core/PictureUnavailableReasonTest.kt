package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PictureUnavailableReasonTest {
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

    @Test fun passwordFieldExplainsPrivacyRefusalWithoutCapturingPicture() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Password", secret = true))).apply {
            photo = byteArrayOf(1, 2, 3)
        }
        val planner = Planner(see, fail)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(0, phone.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable because this screen has hidden codes or password fields. Do not call see again on this screen."
            )
        )
    }

    @Test fun maskedOtpExplainsHiddenCodesRefusalWithoutLeakingDigits() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Verification code 482913"))).apply {
            photo = byteArrayOf(1, 2, 3)
        }
        val planner = Planner(see, fail)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(0, phone.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertTrue(planner.asked.all { "482913" !in it })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable because this screen has hidden codes or password fields. Do not call see again on this screen."
            )
        )
    }

    @Test fun privateShadeNotificationExplainsHiddenAppsRefusal() = runBlocking {
        val closed = Closed(MemoryStore()).apply { add(Closed.Shut("Messages", "example.sms")) }
        val panel = FakePhone(app = "System UI", pack = "com.android.systemui").apply {
            installed = listOf(AppInfo("Messages", "example.sms"))
            rows = listOf(Row(1, Kind.TEXT, "Messages", code = "app_name_text"))
            photo = byteArrayOf(1, 2, 3)
        }
        val planner = Planner(see, fail)
        val result = Pilot(panel, panel, { planner }, { null }, { false }, closed = closed).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(0, panel.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable while notifications from private apps are hidden. Do not call see again here."
            )
        )
    }

    @Test fun partialScreenExplainsPartialReadReason() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Summary"))).apply {
            partial = true
            photo = byteArrayOf(1, 2, 3)
        }
        val planner = Planner(see, fail)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(0, phone.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable because only part of the screen could be read."
            )
        )
    }

    @Test fun nonVisionModelExplainsModelCannotViewPictures() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.TEXT, "Summary"))).apply {
            photo = byteArrayOf(1, 2, 3)
        }
        val planner = Planner(see, fail, sees = false)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(0, phone.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable because this model cannot view pictures. Do not call see again."
            )
        )
    }

    @Test fun keyboardOpenKeepsCloseKeyboardHintIntact() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Note"))).apply {
            keyboardOpen = true
        }
        val planner = Planner(see, fail)
        val result = Pilot(phone, phone, { planner }, { null }, { false }).run(goal)
        assertEquals(Status.FAIL, result.status)
        assertEquals(1, phone.pictures)
        assertTrue(planner.pictures.all { it == null })
        assertEquals(2, planner.asked.size)
        assertTrue(
            planner.asked[1],
            planner.asked[1].endsWith(
                "\nA picture is unavailable while the keyboard is open. Use $close then $see."
            )
        )
    }
}
