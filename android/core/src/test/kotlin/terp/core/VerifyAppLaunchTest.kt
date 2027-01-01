package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class VerifyAppLaunchTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = false
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"Stopped."}""" }.also(onText)
        }
        override fun fresh() {}
    }

    private val mapsApp = AppInfo("Maps", "com.google.android.apps.maps")

    @Test fun openReturningBlankPackageFailsWithoutCountingSwitchOrReturningDone() = runBlocking {
        val localPhone = object : FakePhone(emptyList(), "Launcher", "com.android.launcher") {
            override suspend fun open(app: String): Screen {
                did += "open $app"
                return FakePhone(emptyList(), "Maps", "")
            }
        }.apply { installed = listOf(mapsApp) }

        val localResult = withTimeout(5000) {
            Pilot(localPhone, localPhone, { null }, { null }, { false }).run("Open Maps")
        }
        assertNotEquals(Status.DONE, localResult.status)
        assertEquals(Status.FAIL, localResult.status)
        assertEquals(Line.Key.COULD_NOT_DO.english, localResult.say)

        val modelPhone = object : FakePhone(listOf(Row(1, Kind.BUTTON, "Home")), "Launcher", "com.android.launcher") {
            override suspend fun open(app: String): Screen {
                did += "open $app"
                return FakePhone(emptyList(), "Maps", "")
            }
        }.apply { installed = listOf(mapsApp) }
        val events = mutableListOf<Event>()
        val brain = Prepared(
            """{"do":"open","app":"Maps","say":"Opened Maps."}""",
            """{"do":"fail","say":"Maps did not open."}""",
        )

        val modelResult = withTimeout(5000) {
            Pilot(modelPhone, modelPhone, { brain }, { null }, { false }, { events += it })
                .run("I would like you to take me over to Maps now")
        }
        assertNotEquals(Status.DONE, modelResult.status)
        assertEquals(Status.FAIL, modelResult.status)
        assertEquals(2, brain.asked.size)
        assertTrue(events.any { it is Event.Did && !it.ok && it.act == "open" })
        assertFalse(events.any { it is Event.Did && it.ok && it.act == "open" })
        assertTrue(brain.asked[1], Line.Key.COULD_NOT_DO.english in brain.asked[1])
        assertFalse(brain.asked[1], "Already performed" in brain.asked[1])
    }

    @Test fun openStayingOnLauncherFailsAndGivesPlannerFeedback() = runBlocking {
        val phone = object : FakePhone(listOf(Row(1, Kind.BUTTON, "Search")), "Launcher", "com.android.launcher") {
            override suspend fun open(app: String): Screen {
                did += "open $app"
                return FakePhone(rows, "Launcher", "com.android.launcher")
            }
        }.apply { installed = listOf(mapsApp) }
        val events = mutableListOf<Event>()
        val brain = Prepared(
            """{"do":"open","app":"Maps","say":"Opened Maps."}""",
            """{"do":"fail","say":"Launcher remained in front."}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { false }, { events += it })
                .run("I would like you to take me over to Maps now")
        }
        assertNotEquals(Status.DONE, result.status)
        assertEquals(Status.FAIL, result.status)
        assertEquals(2, brain.asked.size)
        assertTrue(events.any { it is Event.Repair })
        assertTrue(brain.asked[1], Line.Key.COULD_NOT_DO.english in brain.asked[1])
    }

    @Test fun openReachingExpectedPackageSucceeds() = runBlocking {
        val phone = object : FakePhone(listOf(Row(1, Kind.BUTTON, "Search")), "Launcher", "com.android.launcher") {
            override suspend fun open(app: String): Screen {
                did += "open $app"
                this.app = "Maps"
                this.pack = "com.google.android.apps.maps"
                key++
                return this
            }
        }.apply { installed = listOf(mapsApp) }

        val result = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { false }).run("Open Maps")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("open Maps"), phone.did)
        assertEquals("com.google.android.apps.maps", phone.pack)
    }

    @Test fun goReturningBlankPackageDoesNotReturnDone() = runBlocking {
        val localPhone = object : FakePhone(emptyList(), "Notes", "example.notes") {
            override suspend fun go(url: String): Screen {
                did += "go $url"
                return FakePhone(emptyList(), "Browser", "")
            }
        }
        val localResult = withTimeout(5000) {
            Pilot(localPhone, localPhone, { null }, { null }, { false }).run("go to https://example.com")
        }
        assertNotEquals(Status.DONE, localResult.status)
        assertEquals(Status.FAIL, localResult.status)
        assertEquals(Line.Key.COULD_NOT_DO.english, localResult.say)

        val modelPhone = object : FakePhone(listOf(Row(1, Kind.BUTTON, "Next")), "Notes", "example.notes") {
            override suspend fun go(url: String): Screen {
                did += "go $url"
                return FakePhone(emptyList(), "Browser", "")
            }
        }
        val brain = Prepared(
            """{"do":"go","url":"https://example.com","say":"Opened page."}""",
            """{"do":"fail","say":"Browser did not open."}""",
        )
        val modelResult = withTimeout(5000) {
            Pilot(modelPhone, modelPhone, { brain }, { null }, { false })
                .run("Would you get me to https://example.com please")
        }
        assertNotEquals(Status.DONE, modelResult.status)
        assertEquals(Status.FAIL, modelResult.status)
        assertEquals(2, brain.asked.size)
        assertTrue(brain.asked[1], Line.Key.COULD_NOT_DO.english in brain.asked[1])
    }

    @Test fun openingPasswordManagerStillBlocksBeforeCallingPhoneOpen() = runBlocking {
        var openCalls = 0
        val vault = AppInfo("Bitwarden", "com.x8bit.bitwarden")
        val phone = object : FakePhone(listOf(Row(1, Kind.BUTTON, "Next")), "Launcher", "com.android.launcher") {
            override suspend fun open(app: String): Screen {
                openCalls++
                return super.open(app)
            }
        }.apply { installed = listOf(vault, mapsApp) }

        val localResult = withTimeout(5000) {
            Pilot(phone, phone, { null }, { null }, { true }).run("Open Bitwarden")
        }
        assertEquals(Status.FAIL, localResult.status)
        assertTrue(localResult.say, "yourself" in localResult.say)
        assertEquals(0, openCalls)
        assertTrue(phone.did.isEmpty())

        val brain = Prepared(
            """{"do":"open","app":"Bitwarden","say":"Opened Bitwarden."}""",
            """{"do":"key","keys":"home"}""",
        )
        val modelResult = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { true }).run("check my vault")
        }
        assertEquals(Status.FAIL, modelResult.status)
        assertTrue(modelResult.say, "yourself" in modelResult.say)
        assertEquals(1, brain.asked.size)
        assertEquals(0, openCalls)
        assertTrue(phone.did.isEmpty())
    }
}
