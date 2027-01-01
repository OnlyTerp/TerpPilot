package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ArrivedCompoundGoalTest {
    private val next = Row(1, Kind.BUTTON, "Next")
    private val fail = """{"do":"fail","say":"I could not do that."}"""

    private class Planner(vararg val replies: String, override val room: Int = 9000) : Brain {
        override val name = "Prepared"
        override val sees = true
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies[minOf(asked.size, replies.size) - 1].also(onText)
        }
        override fun fresh() {}
    }

    private fun pilot(phone: FakePhone, plan: Brain, yes: Boolean = true) =
        Pilot(phone, phone, { plan }, { null }, { yes })

    @Test fun draftMessageWithThenOpenCalendarDoesNotStopEarly() = runBlocking {
        val phone = FakePhone(listOf(next))
        val planner = Planner(
            """{"do":"message","to":"2025550111","text":"hello","say":"Drafted."}""",
            fail
        )
        val result = pilot(phone, planner).run("Text 2025550111 hello and then open Calendar")
        assertEquals(1, phone.served.size)
        assertEquals("message", phone.served.single().act)
        assertEquals(2, planner.asked.size)
        assertFalse("problem" in planner.asked[1])
        assertEquals(Status.FAIL, result.status)
    }

    @Test fun navigateWithAvoidTollsDoesNotStopEarly() = runBlocking {
        val phone = FakePhone(listOf(next)).apply {
            onServe = {
                app = "Maps"
                pack = "com.google.android.apps.maps"
                rows = listOf(Row(2, Kind.CHECKBOX, "Avoid tolls", selected = false))
                key++
                ""
            }
        }
        val planner = Planner(
            """{"do":"navigate","to":"Central Station","say":"Starting navigation."}""",
            fail
        )
        val result = pilot(phone, planner).run("Navigate to Central Station and avoid tolls")
        assertEquals(1, phone.served.size)
        assertEquals("navigate", phone.served.single().act)
        assertEquals(2, planner.asked.size)
        assertTrue("Avoid tolls" in planner.asked[1])
        assertFalse("problem" in planner.asked[1])
        assertEquals(Status.FAIL, result.status)
    }

    @Test fun midTaskAdditionPreventsOpenArrivedShortCircuit() = runBlocking {
        lateinit var driver: Pilot
        var heard = false
        val phone = object : FakePhone(listOf(next)) {
            init { installed = listOf(AppInfo("Contacts", "example.contacts")) }
            override fun apps(): List<AppInfo> {
                if (!heard) {
                    heard = true
                    assertTrue(driver.hear("and find Mia"))
                }
                return super.apps()
            }
        }
        val planner = Planner(
            """{"do":"open","app":"Contacts","say":"Opened Contacts."}""",
            fail
        )
        driver = pilot(phone, planner)
        val result = driver.run("Open Contacts")
        assertTrue(heard)
        assertEquals(listOf("and find Mia"), driver.added)
        assertEquals(listOf("open Contacts"), phone.did)
        assertEquals(2, planner.asked.size)
        assertFalse("problem" in planner.asked[1])
        assertEquals(Status.FAIL, result.status)
    }

    @Test fun singleStepDraftAndOpenStillFinishImmediately() = runBlocking {
        val draftPhone = FakePhone(listOf(next))
        val draftPlanner = Planner(
            """{"do":"message","to":"Tom","text":"Hello","say":"Drafted."}""",
            fail
        )
        val draftResult = pilot(draftPhone, draftPlanner).run("Text Tom hello")
        assertEquals(1, draftPlanner.asked.size)
        assertEquals(1, draftPhone.served.size)
        assertEquals(Status.DONE, draftResult.status)

        val openPhone = FakePhone(listOf(next))
        val openPlanner = Planner(
            """{"do":"open","app":"Contacts","say":"Opened Contacts."}""",
            fail
        )
        val openResult = pilot(openPhone, openPlanner).run("Take me to Contacts")
        assertEquals(1, openPlanner.asked.size)
        assertEquals(listOf("open Contacts"), openPhone.did)
        assertEquals(Status.DONE, openResult.status)
    }
}
