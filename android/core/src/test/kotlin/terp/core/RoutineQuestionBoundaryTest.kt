package terp.core

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.*
import org.junit.Test

class RoutineQuestionBoundaryTest {
    private val store = MemoryStore()
    private val morning = Routines.Routine("Morning check", listOf("Volume up", "Open Calendar"))
    private val routines = Routines(store).apply { save(morning) }

    @Test fun questionsDoNotMatchEitherFormOfTheName() {
        assertNull(routines.find("Morning check?"))
        assertNull(routines.find("Run my morning check routine？"))
        assertNull(routines.find("Morning check❓"))
        assertNull(routines.find("Morning? check"))
    }

    @Test fun aQuestionRunsNoStepsWithoutAModel() = runBlocking {
        val phone = FakePhone().apply { installed = listOf(AppInfo("Calendar", "example.calendar")) }
        val session = Session(this, null, null, History(store), Settings(store)) { ask, emit ->
            Pilot(phone, phone, { null }, { null }, ask, emit)
        }
        session.routines = routines
        try {
            session.say("Morning check?")
            withTimeout(6000) { session.view.first { it.mode == View.Mode.DONE } }
            assertTrue(phone.did.isEmpty())
            assertTrue(phone.served.isEmpty())
        } finally {
            session.stop()
        }
    }

    @Test fun commandsKeepTheOriginalGoalsInOrder() {
        assertEquals(morning.goals, routines.find("Run my morning check routine.")?.goals)
        assertEquals(morning, routines.find("Mórning check"))
    }

    @Test fun theButtonCanStillRunAnOlderNameWithAQuestionMark() {
        for (name in listOf("Tea?", "My tea routine？")) {
            val tea = Routines.Routine(name, listOf("Set a timer for five minutes"))
            routines.save(tea)
            assertNull(routines.find(name))
            val request = Routines.request(name)
            assertTrue(request.startsWith("run "))
            assertEquals(tea, routines.find(request))
        }
    }
}
