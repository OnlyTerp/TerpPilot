package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class NumberCorrectionTest {
    private val folders = listOf(Row(1, Kind.ROW, "Folder Alpha", box = Box(10, 100, 800, 200)),
        Row(2, Kind.ROW, "Folder Beta", box = Box(10, 210, 800, 310)))
    private fun pilot(phone: FakePhone) = Pilot(phone, phone, { null }, { null }, { false })

    @Test fun correctionUsesTheOfferedNumbers() = runBlocking {
        for (reply in listOf("No, the second one", "Actually, the second one.", "No, I meant the second one", "I meant number 2")) {
            val phone = FakePhone(folders)
            val app = pilot(phone)
            assertEquals(Status.ASK, app.run("Show numbers").status)
            val result = app.run(reply)
            assertEquals(reply, Status.DONE, result.status)
            assertEquals(reply, listOf("press Folder Beta"), phone.did)
            assertFalse(result.usedModel)
        }
    }

    @Test fun changedListIsCheckedBeforeActingOnACorrection() = runBlocking {
        val phone = FakePhone(folders)
        val app = pilot(phone)
        assertEquals(Status.ASK, app.run("Show numbers").status)
        phone.rows = folders.reversed()
        assertEquals(Line.Key.NUMBERS_CHANGED.english, app.run("No, the second one").english)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun refusalsAndQuestionsDoNotSelectANumber() = runBlocking {
        for (reply in listOf("No", "No, don't choose the second one", "Not the second one", "No, the second one?")) {
            val phone = FakePhone(folders)
            val app = pilot(phone)
            assertEquals(Status.ASK, app.run("Show numbers").status)
            app.run(reply)
            assertTrue(reply, phone.did.isEmpty())
        }
    }
}
