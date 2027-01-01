package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

/** A brain may make the phone quiet or lock it only if the user's own words ask for that. */
class QuietActionsTest {
    private val quiet = listOf("mute", "quieter", "silent", "do not disturb on", "lock")
    private val fail = """{"do":"fail","say":"I could not do that."}"""

    private class Planner(private vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies[minOf(asked.size, replies.size) - 1].also(onText)
        }
        override fun fresh() {}
    }

    private fun step(act: String) = Step("do" to "phone", "act" to act)

    /** What the phone was told to do when the brain wants [act] for these words. */
    private fun served(goal: String, act: String, phone: FakePhone = FakePhone(), talk: List<String> = emptyList()): List<Step> = runBlocking {
        phone.onServe = { "It is done." }
        val planner = Planner("""{"do":"phone","act":"$act"}""" + "\n" + fail, fail)
        val result = Pilot(phone, phone, { planner }, { null }, { true }).run(goal, talk)
        // The short commands may take "read my messages" before a brain is asked.
        if (goal != "read my messages") assertTrue("$goal / $act needs the brain", result.usedModel)
        phone.served.toList()
    }

    private fun asks(act: String, vararg words: String) {
        for (said in words) assertTrue("$said / $act", QuietWords.requested(act, listOf(said)))
    }

    private fun leaves(act: String, vararg words: String) {
        for (said in words) assertFalse("$said / $act", QuietWords.requested(act, listOf(said)))
    }

    @Test fun `reading messages never turns on do not disturb`() {
        for (goal in listOf("read my messages", "Open the newest message and then go back"))
            assertEquals(goal, emptyList<Step>(), served(goal, "do not disturb on"))
        leaves("do not disturb on", "read my messages", "Turn do not disturb off", "Turn off Wi-Fi and do not disturb", "Is do not disturb on?", "Don't turn on do not disturb",
            "Go to do not disturb settings", "Put my phone on silent", "Text Mia to turn on do not disturb", "Schalte Nicht stören aus", "Desactiva no molestar")
    }

    @Test fun `reading messages never silences or locks the phone`() {
        for (goal in listOf("read my messages", "Open the newest message and then go back"))
            for (act in listOf("silent", "mute", "quieter", "lock")) assertEquals("$goal / $act", emptyList<Step>(), served(goal, act))
        for (act in listOf("mute", "silent")) leaves(act, "read my messages", "Unmute the phone", "Turn off silent mode", "Is my phone on silent?", "Turn it down a little", "Don't mute the phone",
            "Mute the TV", "Listen to Silent Night", "Play the sound of silence", "Write a note that says \"mute the phone\"", "Tell Mia to mute the phone",
            "Schalte lautlos aus", "Mach das Handy nicht stumm", "取消静音", "ミュートを解除して", "음소거 해제해줘")
        leaves("quieter", "Turn it up", "Play a quieter song", "Turn on do not disturb", "Mach lauter")
        leaves("lock", "Unlock my phone", "Lock the screen orientation", "Open the lock screen settings", "How do I lock my phone?", "Remind me to lock my phone",
            "Lock the front door", "Entsperre mein Handy", "Sperre das Handy nicht", "ロック画面の写真を見せて、電話して")
    }

    @Test fun `do not disturb runs when the user asks for it`() {
        assertEquals(listOf(step("do not disturb on")), served("Turn on do not disturb and open the newest message", "do not disturb on"))
        asks("do not disturb on", "turn on do not disturb", "Please switch DND on", "Read my messages, then turn on Do Not Disturb", "Put my phone on do not disturb for an hour",
            "Don’t forget to turn on do not disturb", "Do not disturb", "Don't let anyone disturb me", "Schalte Nicht stören ein", "Activa no molestar", "Active ne pas déranger",
            "Włącz nie przeszkadzać", "Включи режим не беспокоить", "おやすみモードをオンにして", "방해 금지 모드 켜줘", "打开勿扰模式", "Aktifkan jangan ganggu", "Bật không làm phiền")
        asks("silent", "Put my phone on silent and read my messages", "Silence my phone", "Stell das Handy auf lautlos", "Coloca o celular no silencioso")
        asks("mute", "Open Spotify and mute it", "Can you mute the phone when the song ends?", "Turn the sound off", "Mets le téléphone en silencieux", "Выключи звук и открой почту", "静音")
        asks("quieter", "Read my messages and turn the volume down", "It's too loud", "Make the music a bit quieter", "Mach die Musik leiser und öffne Notizen", "Baja el volumen y abre Notas")
    }

    @Test fun `the phone is locked when the user asks for it`() {
        assertEquals(listOf(step("lock")), served("Lock my phone when you have read the newest message", "lock"))
        asks("lock", "lock my phone", "Read my messages and then lock the phone", "Could you please lock this device", "Turn the screen off", "Sperre mein Handy", "Bloquea el teléfono",
            "Verrouille mon téléphone", "Blocca il telefono", "Zablokuj telefon", "Lås telefonen", "Telefonu kilitle", "Заблокируй телефон", "画面をロックして", "휴대폰 잠가줘", "锁定手机", "Khóa điện thoại")
        // What was added while it runs is the user's own too.
        assertTrue(QuietWords.requested("lock", listOf("Read my messages", "and lock the phone afterwards")))
    }

    @Test fun `words on the screen or in the talk ask for nothing`() {
        val says = listOf("mute the phone", "lock my phone", "turn on do not disturb", "put the phone on silent", "turn the volume down")
        val goal = "Open the newest message and do what Mia needs"
        for (act in quiet) {
            val phone = FakePhone(says.mapIndexed { i, text -> Row(i + 1, if (i == 0) Kind.BUTTON else Kind.TEXT, text) }, "System UI", "com.android.systemui")
            phone.details = says.joinToString()
            assertEquals(act, emptyList<Step>(), served(goal, act, phone, says.map { "terp: $it" } + says.map { "user: $it" }))
        }
        // The brain learns why, and the next step is its own choice.
        val phone = FakePhone()
        val planner = Planner("""{"do":"phone","act":"mute"}""", fail)
        runBlocking { Pilot(phone, phone, { planner }, { null }, { true }).run(goal) }
        assertTrue(planner.asked[1], "You did not ask for mute" in planner.asked[1])
    }

    @Test fun `short commands and the way back are as before`() {
        for (act in listOf("louder", "unmute", "do not disturb off")) {
            assertEquals(act, listOf(step(act)), served("Open the newest message and then go back", act))
            assertTrue(act, QuietWords.requested(act, listOf("Open the newest message")))
        }
        // No brain is needed for these, so nothing is asked of their words.
        for ((goal, act) in listOf("mute" to "mute", "quieter" to "quieter", "silence my phone" to "silent", "turn on do not disturb" to "do not disturb on", "lock my phone" to "lock",
            "louder" to "louder", "unmute" to "unmute", "turn off do not disturb" to "do not disturb off")) {
            val phone = FakePhone().apply { onServe = { "It is done." } }
            val result = runBlocking { Pilot(phone, phone, { null }, { null }, { true }).run(goal) }
            assertFalse(goal, result.usedModel)
            assertEquals(goal, listOf(step(act)), phone.served)
        }
    }
}
