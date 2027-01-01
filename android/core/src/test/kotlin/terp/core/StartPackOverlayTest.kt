package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

class StartPackOverlayTest {
    private val mail = FakePhone(app = "Mail", pack = "com.example.mail").apply { title = "Inbox" }
    private val maps = FakePhone(app = "Maps", pack = "com.google.android.apps.maps")

    private fun assertStartedInMail(vararg screens: FakePhone) = runBlocking {
        val phone = screens.first()
        val prompts = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Scripted"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                prompts += text
                val next = screens.getOrNull(prompts.size)
                    ?: return """{"do":"answer","say":"Finished."}""".also(onText)
                phone.front = next
                return """{"do":"look"}""".also(onText)
            }
        }
        Pilot(phone, phone, { brain }, { null }, { false }).run("Check which apps appear in sequence")
        assertEquals(phone.pack, screens.size, prompts.size)
        val starts = prompts.map { prompt -> prompt.lines().filter { it.startsWith("Started in ") } }
        assertEquals(phone.pack, List(screens.size - 1) { emptyList<String>() }, starts.dropLast(1))
        assertEquals(phone.pack, listOf("""Started in "Mail" ("Inbox")"""), starts.last())
    }

    @Test fun permissionControllerIsSkipped() {
        for (pack in listOf("com.android.permissioncontroller", "com.google.android.permissioncontroller")) {
            assertStartedInMail(FakePhone(app = "Permission controller", pack = pack), mail, maps)
        }
    }

    @Test fun systemUiIsSkipped() {
        assertStartedInMail(FakePhone(app = "System UI", pack = "com.android.systemui"), mail, maps)
    }

    @Test fun chooserIsSkipped() {
        for (pack in listOf("android", "com.android.intentresolver")) {
            assertStartedInMail(FakePhone(app = "Open with", pack = pack), mail, maps)
        }
    }

    @Test fun firstAppIsRememberedAfterSwitchingApps() {
        assertStartedInMail(mail, FakePhone(app = "Notes", pack = "com.example.notes"))
    }

    @Test fun screenWithSecretRowIsSkipped() {
        val field = Row(1, Kind.FIELD, "Entry", secret = true)
        assertStartedInMail(FakePhone(listOf(field), "Account", "com.example.account"), mail, maps)
    }
}
