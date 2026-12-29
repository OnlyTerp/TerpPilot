package com.onlyterp.terppilot.bubble

import com.onlyterp.terppilot.bubble.Consent.Shut
import org.junit.Assert.*
import org.junit.Test
import terp.core.Shown

class ConsentTest {
    private var time = 10_000L
    private var here = true
    private val told = mutableListOf<Shown>()
    private val answers = mutableListOf<Boolean>()
    private fun ask(possible: Boolean = true) = Consent(possible, { time }, { told += it }, { answers += it }, { here })
    /** On the screen, awake, one page. */
    private fun ready(pages: Int = 1) = ask().apply { cut(pages); still(false); time += 500; pass() }

    @Test fun `the session hears that it is shut before anything is drawn`() {
        ask()
        assertFalse(told.single().all)
    }

    @Test fun `yes sleeps for half a second after the card stands still, and longer if a finger was there`() {
        val gate = ask().apply { cut(1) }
        assertEquals(Shut.MOMENT, gate.shut)
        assertFalse(gate.yes())
        gate.still(false)
        time += 499
        assertFalse(gate.yes())
        time += 1
        assertTrue(gate.yes())
        val slow = ask().apply { cut(1); still(true) }
        time += 1499
        assertFalse(slow.yes())
        time += 1
        assertTrue(slow.yes())
        assertEquals(listOf(true, true), answers)
    }

    @Test fun `a finger that came down while yes was asleep does not count`() {
        val gate = ask().apply { cut(1); still(false) }
        val down = time + 400
        time += 800
        assertFalse(gate.yes(down))
        assertTrue(gate.yes(time))
    }

    @Test fun `a card that moves again starts to wait again`() {
        val gate = ready()
        gate.still(false)
        assertFalse(gate.yes())
        assertFalse(told.last().all)
    }

    @Test fun `yes is on the last page only`() {
        val gate = ready(3)
        for (page in 0..1) {
            assertEquals(Shut.PAGES, gate.shut)
            assertFalse(gate.yes())
            gate.next(); gate.still(false); time += 2000; gate.pass()
        }
        assertTrue(told.last().all)
        gate.back()
        assertFalse(gate.yes())
        assertFalse(told.last().all)
        gate.next(); gate.still(false); time += 2000
        assertTrue(gate.yes())
        assertTrue(told.last().all)
    }

    @Test fun `a new cut starts on the first page`() {
        val gate = ready(3).apply { next(); next(); still(false); time += 2000 }
        gate.cut(2); gate.still(false); time += 2000
        assertEquals(0, gate.shown!!.page)
        assertFalse(gate.yes())
    }

    @Test fun `without room there is no yes, and showing the app is a no`() {
        val gate = ask().apply { cut(null); still(false); time += 9000 }
        assertEquals(Shut.HAND, gate.shut)
        assertFalse(gate.yes())
        assertTrue(gate.leave())
        assertEquals(listOf(false), answers)
        assertFalse(told.any { it.all })
    }

    @Test fun `what core cannot name has no yes, and showing the app means that the person does it`() {
        val gate = ask(possible = false).apply { cut(1); still(false); time += 9000; pass() }
        assertFalse(gate.yes())
        assertFalse(told.any { it.all })
        assertTrue(gate.leave())
        assertEquals(listOf(true), answers)
    }

    @Test fun `nothing that lies over it, and all of it again after that`() {
        val gate = ready(2).apply { next(); still(false); time += 2000; pass() }
        assertTrue(told.last().all)
        gate.cover(true)
        assertEquals(Shut.COVERED, gate.shut)
        assertFalse(told.last().all)
        gate.still(false); time += 2000
        assertFalse(gate.yes())
        gate.cover(false); gate.still(false); time += 2000
        assertEquals(Shut.PAGES, gate.shut)
        gate.next(); gate.still(false); time += 2000
        assertTrue(gate.yes())
    }

    @Test fun `showing the app ends the question, and an old yes counts no more`() {
        val gate = ready()
        assertTrue(gate.leave())
        assertFalse(gate.yes())
        assertFalse(told.last().all)
        assertEquals(listOf(false), answers)
    }

    @Test fun `not for an older question or a locked phone`() {
        val gate = ready()
        here = false
        assertFalse(gate.yes())
        assertTrue(answers.isEmpty())
    }

    @Test fun `it answers once, and no always works`() {
        val gate = ready()
        assertTrue(gate.yes())
        assertFalse(gate.yes()); assertFalse(gate.no()); assertFalse(gate.leave())
        assertEquals(listOf(true), answers)
        val early = ask()
        assertTrue(early.no())
        assertFalse(early.yes())
        assertEquals(listOf(true, false), answers)
    }
}
