package terp.core

import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RepeatedLaunchLoopTest {
    private class Scripted(vararg val turns: suspend ((String) -> Unit) -> Unit) : Brain {
        override val name = "Scripted"
        override val room = 9000
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            turns.getOrElse(asked.lastIndex) { { out -> out("""{"do":"look"}""") } }(onText)
            return ""
        }
        override fun fresh() {}
    }

    private fun says(text: String): suspend ((String) -> Unit) -> Unit = { it(text) }

    private fun multiAppPhone(
        changingReads: Boolean = false,
    ): FakePhone = object : FakePhone(listOf(Row(1, Kind.TEXT, "Home")), "Notes", "example.notes") {
        init {
            installed = listOf(
                AppInfo("Notes", "example.notes"),
                AppInfo("Settings", "com.android.settings"),
                AppInfo("Maps", "example.maps"),
                AppInfo("Mail", "example.mail"),
                AppInfo("AppA", "example.appa"),
                AppInfo("AppB", "example.appb"),
            )
            if (changingReads) {
                onRead = { rows = listOf(Row(1, Kind.TEXT, "$app tick $reads")) }
            }
        }

        override suspend fun open(app: String): Screen {
            did += "open $app"
            val info = installed.firstOrNull { it.name.equals(app, true) || it.pack.equals(app, true) }
            this.app = info?.name ?: app
            this.pack = info?.pack ?: "example.${app.lowercase()}"
            this.title = this.app
            this.rows = listOf(Row(1, Kind.TEXT, "${this.app} screen"))
            key++
            return this
        }
    }

    @Test fun repeatedOpenSettingsBypassingGoneWithWaitThrowsFinishOneEnding() = runBlocking {
        val phone = multiAppPhone()
        val events = mutableListOf<Event>()
        val brain = Scripted(
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"wait","seconds":0.01}{"do":"open","app":"Settings"}"""),
            says("""{"do":"wait","seconds":0.01}{"do":"open","app":"Settings"}"""),
            says("""{"do":"fail","say":"Stopped."}"""),
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, { true }, { events += it })
        val result = withTimeout(5000) { pilot.run("Adjust the layout in Settings") }

        assertEquals(Status.FAIL, result.status)
        assertEquals(listOf("open Settings", "open Settings"), phone.did)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.FINISH_ONE_ENDING.english in brain.asked.last())
    }

    @Test fun oscillatingAppAAndAppBCountsOnlyTwoUniqueAppSwitches() = runBlocking {
        val phone = multiAppPhone(changingReads = true)
        val brain = Scripted(
            says("""{"do":"open","app":"AppA"}"""),
            says("""{"do":"open","app":"AppB"}"""),
            says("""{"do":"open","app":"AppA"}"""),
            says("""{"do":"open","app":"AppB"}"""),
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, { true })
        val result = withTimeout(10_000) { pilot.run("Coordinate tasks across AppA and AppB") }

        // 2 unique appSwitches (2 * 4 = 8) + 4 progressSteps (4 / 2 = 2) => bonus 10 => 22 turns.
        // Without unique-package deduplication, 4 switches would saturate bonus to 12 => 24 turns.
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(listOf("open AppA", "open AppB", "open AppA", "open AppB"), phone.did)
        assertEquals(22, brain.asked.size)
    }

    @Test fun legitimateTwoAppWorkflowCountsTwoUniqueAppSwitches() = runBlocking {
        val phone = multiAppPhone(changingReads = true)
        val brain = Scripted(
            says("""{"do":"open","app":"Mail"}"""),
            says("""{"do":"open","app":"Maps"}"""),
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, { true })
        val result = withTimeout(10_000) { pilot.run("Coordinate tasks across Mail and Maps") }

        // 2 unique appSwitches (2 * 4 = 8) + 2 progressSteps (2 / 2 = 1) => bonus 9 => 21 turns.
        assertEquals(Status.UNPROVEN, result.status)
        assertEquals(listOf("open Mail", "open Maps"), phone.did)
        assertEquals(21, brain.asked.size)
    }

    @Test fun midTaskHearCorrectionResetsLaunchCountAndAllowsRelaunch() = runBlocking {
        val phone = multiAppPhone()
        val events = mutableListOf<Event>()
        lateinit var pilot: Pilot
        val brain = Scripted(
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"wait","seconds":0.01}{"do":"open","app":"Settings"}"""),
            { _ ->
                assertTrue(pilot.hear("Also open Settings again"))
                awaitCancellation()
            },
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"done","expect":[{"shows":"Settings screen"}],"say":"Reopened Settings."}"""),
        )
        pilot = Pilot(phone, phone, { brain }, { null }, { true }, { events += it })
        val result = withTimeout(5000) { pilot.run("Adjust the layout in Settings") }

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("open Settings", "open Settings", "open Settings"), phone.did)
        assertTrue(events.none { it is Event.Repair })
    }

    @Test fun settingsMapsSettingsRoundTripAllowedOnceBeforeCappingFurtherLoops() = runBlocking {
        val phone = multiAppPhone()
        val events = mutableListOf<Event>()
        val brain = Scripted(
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"open","app":"Maps"}"""),
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"open","app":"Maps"}"""),
            says("""{"do":"open","app":"Settings"}"""),
            says("""{"do":"fail","say":"Stopped loop."}"""),
        )
        val pilot = Pilot(phone, phone, { brain }, { null }, { true }, { events += it })
        val result = withTimeout(5000) { pilot.run("Compare preferences in Settings and Maps") }

        assertEquals(Status.FAIL, result.status)
        assertEquals(listOf("open Settings", "open Maps", "open Settings", "open Maps"), phone.did)
        assertEquals(1, events.count { it is Event.Repair })
        assertTrue(Line.Key.FINISH_ONE_ENDING.english in brain.asked.last())
    }
}
