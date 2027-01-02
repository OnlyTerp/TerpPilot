package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class N40HistorySameTimestampTest {
    @Test fun removeAndRestoreWorkWhenEntriesShareATimestamp() {
        val store = MemoryStore()
        val now = 100_000_000L
        val history = History(store) { now }
        history.days = 1

        val first = History.Entry(now, "Open Maps", Status.DONE, "Opened Maps", listOf("Open Maps"))
        val second = History.Entry(now, "Battery", Status.DONE, "80%", listOf("Battery"))
        history.add(first)
        history.add(second)
        assertEquals(listOf(second, first), history.read())

        // Unmatched entry at the same timestamp must still be rejected.
        assertFalse(history.remove(first.copy(said = "Other")))

        // Deleting one of two same-millisecond entries must succeed and leave the other intact.
        assertTrue(history.remove(first))
        assertEquals(listOf(second), history.read())

        // Restoring the deleted entry must succeed even though another entry has the same timestamp.
        assertTrue(history.restore(first))
        assertEquals(setOf(first, second), history.read()!!.toSet())
        assertEquals(2, history.read()!!.size)

        // Restoring the exact same entry again must still be rejected.
        assertFalse(history.restore(first))

        // Both entries can be deleted one by one.
        assertTrue(history.remove(first))
        assertTrue(history.remove(second))
        assertEquals(emptyList<History.Entry>(), history.read())
    }

    @Test fun removeDeletesOneCopyOfIdenticalSameTimestampEntries() {
        val store = MemoryStore()
        val now = 100_000_000L
        val history = History(store) { now }
        history.days = 1

        val item = History.Entry(now, "Battery", Status.DONE, "80%", listOf("Battery"))
        history.add(item)
        history.add(item)
        assertEquals(listOf(item, item), history.read())

        assertTrue(history.remove(item))
        assertEquals(listOf(item), history.read())
        assertTrue(history.remove(item))
        assertEquals(emptyList<History.Entry>(), history.read())
    }
}
