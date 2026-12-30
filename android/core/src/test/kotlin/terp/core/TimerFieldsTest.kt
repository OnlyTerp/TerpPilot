package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class TimerFieldsTest {
    private class Planner(vararg replies: String) : Brain {
        override val name = "Test"
        override val room = 9000
        private val turns = ArrayDeque(replies.toList())
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            val next = turns.removeFirstOrNull() ?: """{"do":"fail","say":"Check the request."}"""
            return next.also(onText)
        }
        override fun fresh() {}
    }

    @Test fun aRepairCanStartExactlyOneTimer() = runBlocking {
        val phone = FakePhone().apply { onServe = { "The timer is running." } }
        val brain = Planner("""{"do":"timer","minutes":1,"seconds":30}""",
            """{"do":"timer","seconds":90}""" + "\n" + """{"do":"answer","say":"Started."}""")
        Pilot(phone, phone, { brain }, { null }, { true }).run("Count down for ninety seconds")
        assertEquals(listOf(Step("do" to "timer", "seconds" to 90)), phone.served)
    }

    @Test fun conflictingOrOutOfRangeTimersNeverReachClock() = runBlocking {
        for (fields in listOf(""" "cancel":"tea","seconds":60 """, """ "cancel":"tea","minutes":1 """,
            """ "minutes":null,"seconds":90 """, """ "seconds":0 """, """ "minutes":1441 """,
            """ "seconds":86401 """, """ "cancel":null """)) {
            val phone = FakePhone()
            val brain = Planner("""{"do":"timer",$fields}""")
            Pilot(phone, phone, { brain }, { null }, { true }).run("Manage my tea countdown")
            assertTrue(fields, phone.served.isEmpty() && phone.did.isEmpty())
        }
    }

    @Test fun aDurationOrLabelCannotBeSilentlyDiscarded() = runBlocking {
        for (fields in listOf(""" "hours":1,"minutes":30 """, """ "seconds":90,"repeat":3 """,
            """ "cancel":"tea","for":"pasta" """, """ "minutes":5,"for":["tea"] """)) {
            val phone = FakePhone()
            val brain = Planner("""{"do":"timer",$fields}""")
            Pilot(phone, phone, { brain }, { null }, { true }).run("Manage my tea countdown")
            assertTrue(fields, phone.served.isEmpty() && phone.did.isEmpty())
        }
    }

    @Test fun fractionalMinutesAndTheUpperLimitStillWork() = runBlocking {
        for (value in listOf(1.5, 1440.0)) {
            val phone = FakePhone().apply { onServe = { "The timer is running." } }
            val brain = Planner("""{"do":"timer","minutes":$value}""")
            Pilot(phone, phone, { brain }, { null }, { true }).run("Start the requested countdown")
            assertEquals(value, phone.served.single().double("minutes")!!, 0.0)
        }
    }
}
