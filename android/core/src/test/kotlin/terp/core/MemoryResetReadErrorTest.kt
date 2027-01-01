package terp.core

import java.io.IOException
import org.junit.Assert.*
import org.junit.Test

class MemoryResetReadErrorTest {
    private val saved = MemoryStore()
    private var unavailable: String? = null
    private val deletes = mutableListOf<String>()
    private var writes = 0
    private val store = object : Store {
        override fun read(name: String): String? {
            if (name == unavailable) throw IOException()
            return saved.read(name)
        }

        override fun write(name: String, text: String) {
            writes++
            saved.write(name, text)
        }

        override fun delete(name: String) {
            deletes.add(name)
            saved.delete(name)
        }
    }
    private val notes = Notes(store)
    private val routines = Routines(store)
    private val morning = Routines.Routine("Morning", listOf("Open Maps", "Battery"))

    @Test fun `a failed read during reset leaves the original note intact`() {
        Notes(saved).add("Tea")
        unavailable = "notes"
        assertTrue(notes.damaged)
        assertTrue(notes.all.isEmpty())
        val failure = assertThrows(Trouble::class.java) { notes.startAgain() }
        assertEquals(Line.Key.NOTES_UNREADABLE, failure.line?.key)
        assertTrue(deletes.isEmpty())
        assertEquals(0, writes)
        unavailable = null
        assertEquals(listOf("Tea"), notes.all)
    }

    @Test fun `a failed read during reset leaves the original routine and goals intact`() {
        Routines(saved).save(morning)
        unavailable = "routines"
        assertTrue(routines.damaged)
        assertNull(routines.read())
        val failure = assertThrows(Trouble::class.java) { routines.startAgain() }
        assertEquals(Line.Key.ROUTINES_UNREADABLE, failure.line?.key)
        assertTrue(deletes.isEmpty())
        assertEquals(0, writes)
        unavailable = null
        assertEquals(listOf(morning), routines.all)
    }

    @Test fun `reset rechecks files repaired since damage was shown`() {
        saved.write("notes", "{")
        saved.write("routines", "{")
        assertTrue(notes.damaged)
        assertTrue(routines.damaged)
        saved.write("notes", """["Tea"]""")
        saved.write("routines", """[{"name":"Morning","goals":["Open Maps","Battery"]}]""")
        notes.startAgain()
        routines.startAgain()
        assertTrue(deletes.isEmpty())
        assertEquals(0, writes)
        assertEquals(listOf("Tea"), notes.all)
        assertEquals(listOf(morning), routines.all)
    }

    @Test fun `explicit reset deletes only the selected malformed file once`() {
        saved.write("notes", "{")
        saved.write("routines", "{")
        notes.startAgain()
        assertEquals(listOf("notes"), deletes)
        assertNull(saved.read("notes"))
        assertEquals("{", saved.read("routines"))
        routines.startAgain()
        assertEquals(listOf("notes", "routines"), deletes)
        assertNull(saved.read("routines"))
        assertEquals(0, writes)
    }

    @Test fun `reset of missing or valid files never writes or deletes`() {
        notes.startAgain()
        routines.startAgain()
        Notes(saved).add("Tea")
        Routines(saved).save(morning)
        notes.startAgain()
        routines.startAgain()
        assertTrue(deletes.isEmpty())
        assertEquals(0, writes)
        assertEquals(listOf("Tea"), notes.all)
        assertEquals(listOf(morning), routines.all)
    }
}
