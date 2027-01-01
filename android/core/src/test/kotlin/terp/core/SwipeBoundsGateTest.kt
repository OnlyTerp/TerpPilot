package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SwipeBoundsGateTest {
    private val see = """{"do":"see"}"""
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

    @Test fun swipeLandingOnDeleteOrSendButtonTriggersMappedRiskAndFacts() = runBlocking {
        val delete = Row(1, Kind.BUTTON, "Delete", box = Box(800, 900, 1000, 1100))
        val doc = Row(2, Kind.TEXT, "Report.pdf", box = Box(50, 100, 400, 200))
        val swipeJson = """{"do":"swipe","from":[100,500],"to":[900,500],"on":"track"}"""
        val swipeStep = Step.parse(swipeJson)!!

        val phone = FakePhone(listOf(delete, doc)).apply {
            width = 1000
            height = 2000
            photo = byteArrayOf(1)
        }
        assertNull(Gate.at(swipeStep, phone, phone.width, phone.height))
        assertEquals(1, Gate.atPoint(swipeStep, "to", phone, phone.width, phone.height)?.id)

        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { Planner(see, swipeJson + fail) }, { null }, { false }, {
            if (it is Event.Hold) holds += it
        }).run("Swipe across the screen")
        assertEquals(Status.DECLINED, result.status)
        assertEquals(1, holds.size)
        assertTrue("Delete" in holds.single().question)
        assertEquals(Asked.Deed.DELETE, holds.single().asked?.deed)
        assertEquals(Event.Hold.Action.DELETE, holds.single().action)
        assertTrue(phone.did.isEmpty())

        assertNotNull(Gate.ruledOut(swipeStep, phone, "Swipe across the screen, don't delete"))
        val refusedHolds = mutableListOf<Event.Hold>()
        val refused = Pilot(phone, phone, { Planner(see, swipeJson + fail) }, { null }, { true }, {
            if (it is Event.Hold) refusedHolds += it
        }).run("Swipe across the screen, don't delete")
        assertEquals(Status.FAIL, refused.status)
        assertTrue(Line.Key.RULED_OUT_DELETE.english in refused.say)
        assertTrue(refusedHolds.isEmpty())
        assertTrue(phone.did.isEmpty())
    }

    @Test fun zeroDistanceSwipeIsRejected() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Slider", box = Box(400, 900, 600, 1100)))).apply {
            width = 1000
            height = 2000
            photo = byteArrayOf(1)
        }
        val planner = Planner(see, """{"do":"swipe","from":[500,500],"to":[500,500],"on":"slider"}""" + fail, fail)
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { planner }, { null }, { true }, {
            if (it is Event.Hold) holds += it
        }).run("Move the slider")
        assertEquals(Status.FAIL, result.status)
        assertTrue(phone.did.isEmpty())
        assertTrue(holds.isEmpty())
        assertEquals(3, planner.asked.size)
        assertTrue(Line.Key.UNREADABLE_STEP.english in planner.asked.last())
    }

    @Test fun threeElementOrOutOfRangeOrStringSwipeCoordsRejected() = runBlocking {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Slider", box = Box(0, 0, 1000, 2000)))).apply {
            width = 1000
            height = 2000
            photo = byteArrayOf(1)
        }
        for (bad in listOf("[500,500,1]", "[-1,500]", "[500,1001]", """["500","500"]""")) {
            val swipeJson = """{"do":"swipe","from":$bad,"to":[900,500],"on":"slider"}"""
            val step = Step.parse(swipeJson)!!
            assertNull(bad, Gate.at(step, phone, phone.width, phone.height))
            assertNull(bad, Gate.atPoint(step, "from", phone, phone.width, phone.height))

            val planner = Planner(see, swipeJson + fail, fail)
            val holds = mutableListOf<Event.Hold>()
            val result = Pilot(phone, phone, { planner }, { null }, { true }, {
                if (it is Event.Hold) holds += it
            }).run("Move the slider")
            assertEquals(bad, Status.FAIL, result.status)
            assertTrue(bad, phone.did.isEmpty())
            assertTrue(bad, holds.isEmpty())
            assertTrue(bad, Line.Key.UNREADABLE_STEP.english in planner.asked.last())
        }

        val floatStep = Step.parse("""{"do":"swipe","from":[500.0,500.0],"to":[900.0,500.0],"on":"slider"}""")!!
        assertEquals(1, Gate.at(floatStep, phone, phone.width, phone.height)?.id)
        val fractionalStep = Step.parse("""{"do":"swipe","from":[500.5,500],"to":[900,500],"on":"slider"}""")!!
        assertNull(Gate.at(fractionalStep, phone, phone.width, phone.height))
    }

    @Test fun howHoldOnSwipeIsRejectedWhilePointHoldWorks() = runBlocking {
        val swipePhone = FakePhone(listOf(Row(1, Kind.BUTTON, "Slider", box = Box(0, 0, 1000, 2000)))).apply {
            width = 1000
            height = 2000
            photo = byteArrayOf(1)
        }
        val swipePlanner = Planner(see, """{"do":"swipe","from":[100,500],"to":[900,500],"on":"slider","how":"hold"}""" + fail, fail)
        val swipeHolds = mutableListOf<Event.Hold>()
        val swipeResult = Pilot(swipePhone, swipePhone, { swipePlanner }, { null }, { true }, {
            if (it is Event.Hold) swipeHolds += it
        }).run("Move the slider")
        assertEquals(Status.FAIL, swipeResult.status)
        assertTrue(swipePhone.did.isEmpty())
        assertTrue(swipeHolds.isEmpty())
        assertTrue(Line.Key.UNREADABLE_STEP.english in swipePlanner.asked.last())

        val pointPhone = FakePhone(listOf(Row(1, Kind.BUTTON, "Next", box = Box(400, 900, 600, 1100)))).apply {
            width = 1000
            height = 2000
            photo = byteArrayOf(1)
        }
        val pointPlanner = Planner(see, """{"do":"point","x":500,"y":500,"on":"Next","how":"hold"}""" + fail, fail)
        val pointHolds = mutableListOf<Event.Hold>()
        Pilot(pointPhone, pointPhone, { pointPlanner }, { null }, { true }, {
            if (it is Event.Hold) pointHolds += it
        }).run("Hold the button")
        assertEquals(listOf("tap 500 1000 true"), pointPhone.did)
        assertEquals(1, pointHolds.size)
        assertEquals(Event.Hold.Action.HOLD, pointHolds.single().action)
    }
}
