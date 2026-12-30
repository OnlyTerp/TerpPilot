package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class CompoundLaunchTest {
    private val apps = listOf(AppInfo("Maps", "example.maps"))

    @Test fun anUnresolvedSecondPartIsNotPartOfTheAppName() = runBlocking {
        for (goal in listOf("Launch Maps then turn the volume up and check the route",
            "Open Maps then turn the volume up and stay in the app", "Launch Maps. Check the route")) {
            val phone = FakePhone().apply { installed = apps }
            val brain = object : Brain {
                override val name = "Test"
                override val room = 9000
                override fun fresh() {}
                override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                    assertTrue(text, text.contains(goal))
                    return """{"do":"ask","say":"Which route?"}""".also(onText)
                }
            }
            val result = Pilot(phone, phone, { brain }, { null }, { false }).run(goal)
            assertEquals(goal, Status.ASK, result.status)
            assertTrue(goal, result.usedModel)
            assertTrue(goal, phone.did.isEmpty() && phone.served.isEmpty())
        }
    }

    @Test fun aSingleMissingAppStillStopsLocally() = runBlocking {
        for (goal in listOf("Launch Calendar", "Open the Calendar app")) {
            val phone = FakePhone().apply { installed = apps }
            val result = Pilot(phone, phone, { error("Unexpected planner") }, { null }, { false }).run(goal)
            assertEquals(goal, Status.FAIL, result.status)
            assertFalse(result.usedModel)
            assertTrue(phone.did.isEmpty() && phone.served.isEmpty())
        }
    }
}
