package terp.core

import org.junit.Assert.*
import org.junit.Test

class PreviewVolumeUndoTest {
    private val volume = PreviewVolume()

    private fun change(before: Int, requested: Int, actual: Int = requested, max: Int = 5) {
        volume.beginChange()
        volume.verified(before, requested, actual, max)
    }

    @Test fun verifiedChangeCanBeUndoneOnce() {
        change(4, 5)
        assertEquals(4, volume.takeUndo(5, 5))
        assertNull(volume.takeUndo(5, 5))
    }

    @Test fun louderAtMaximumLeavesNoOlderUndo() {
        change(4, 5)
        change(5, 5)
        assertNull(volume.takeUndo(5, 5))
    }

    @Test fun outsideChangeSpendsTheUndo() {
        change(4, 5)
        assertNull(volume.takeUndo(3, 5))
        assertNull(volume.takeUndo(5, 5))
    }

    @Test fun failedReadbackCannotBeUndone() {
        change(3, 5, actual = 4)
        assertNull(volume.takeUndo(4, 5))
        assertNull(volume.takeUndo(5, 5))
    }

    @Test fun repeatedMuteKeepsOnlyTheUnmuteTarget() {
        change(4, 0)
        change(0, 0)
        assertNull(volume.takeUndo(0, 5))
        assertEquals(4, volume.unmuteTarget)
    }
}
