package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class UndoReliabilityTest {
    private val initialBox = Box(40, 1100, 860, 1220)
    private val shiftedBox = Box(40, 2100, 860, 2220)
    private val setAfter =
        """{"do":"set","id":1,"value":"After"}{"do":"done","expect":[{"id":1,"value":"After"}],"say":"Updated."}"""

    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        private var turn = 0
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
    }

    private fun notePhone(box: Box = initialBox) =
        FakePhone(listOf(Row(1, Kind.FIELD, "Note", value = "Before", box = box)))

    private fun pilot(phone: FakePhone, vararg replies: String) =
        Pilot(phone, phone, { Prepared(*replies) }, { null }, { true })

    @Test fun undoWhileLockedPreservesEditsUntilUnlocked() = runBlocking {
        val phone = notePhone()
        val p = pilot(phone, setAfter)

        val edited = p.run("Update the note")
        assertEquals(Status.DONE, edited.status)
        assertTrue(edited.undo)
        assertEquals("After", phone.row(1)?.value)

        phone.locked = true
        phone.did.clear()
        val locked = p.run("undo")
        assertEquals(Status.FAIL, locked.status)
        assertEquals(Line.Key.UNLOCK_FIRST.english, locked.say)
        assertEquals("After", phone.row(1)?.value)
        assertTrue(phone.did.isEmpty())

        phone.locked = false
        val unlocked = p.run("undo")
        assertEquals(Status.DONE, unlocked.status)
        assertEquals("Before", phone.row(1)?.value)
        assertEquals(listOf("set Note"), phone.did)
    }

    @Test fun undoSucceedsWhenKeyboardDismissalShiftsFieldBox() = runBlocking {
        val phone = notePhone(initialBox)
        val p = pilot(phone, setAfter)

        val edited = p.run("Update the note")
        assertEquals(Status.DONE, edited.status)
        assertTrue(edited.undo)
        assertEquals("After", phone.row(1)?.value)

        phone.replace(phone.row(1)!!.copy(box = shiftedBox))
        phone.did.clear()
        val undone = p.run("undo")
        assertEquals(Status.DONE, undone.status)
        assertEquals("Before", phone.row(1)?.value)
        assertEquals(listOf("set Note"), phone.did)
    }

    @Test fun externalValueEditStillFailsWithUndoChangedAndSeals() = runBlocking {
        val phone = notePhone()
        val p = pilot(phone, setAfter)

        val edited = p.run("Update the note")
        assertEquals(Status.DONE, edited.status)
        assertTrue(edited.undo)

        phone.replace(phone.row(1)!!.copy(value = "Manual"))
        phone.did.clear()
        val failed = p.run("undo")
        assertEquals(Status.FAIL, failed.status)
        assertEquals(Line.Key.UNDO_CHANGED.english, failed.say)
        assertEquals("Manual", phone.row(1)?.value)
        assertTrue(phone.did.isEmpty())

        // Sealing prevents a later undo even if the field returns to the old post-edit value.
        phone.replace(phone.row(1)!!.copy(value = "After"))
        val sealed = p.run("undo")
        assertEquals(Status.FAIL, sealed.status)
        assertEquals(Line.Key.NOTHING_TO_UNDO.english, sealed.say)
        assertEquals("After", phone.row(1)?.value)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun differentPageStillRefusesUndo() = runBlocking {
        for (mutate in listOf<FakePhone.() -> Unit>({ title = "Other note" }, { key++ })) {
            val phone = notePhone()
            val p = pilot(phone, setAfter)

            val edited = p.run("Update the note")
            assertEquals(Status.DONE, edited.status)
            assertTrue(edited.undo)

            phone.mutate()
            phone.did.clear()
            val refused = p.run("undo")
            assertEquals(Status.FAIL, refused.status)
            assertEquals(Line.Key.UNDO_CHANGED.english, refused.say)
            assertEquals("After", phone.row(1)?.value)
            assertTrue(phone.did.isEmpty())
        }
    }
}
