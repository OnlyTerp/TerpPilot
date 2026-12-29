package com.onlyterp.terppilot.hands

import org.junit.Assert.*
import org.junit.Test

class TreeTest {
    // The loop in Tree.inspect, for children without children of their own.
    private fun finishes(children: Int, before: Int, limit: Int): Boolean {
        var seen = before
        repeat(children) {
            if (seen >= limit) return false
            seen++
        }
        return true
    }

    @Test fun `a list is given up at once only if it could never be read to the end`() {
        for (limit in 1..12) for (seen in 1..limit + 1) for (children in 0..15) {
            if (children == 0 && seen > limit) continue
            assertEquals("$children after $seen of $limit", !finishes(children, seen, limit), tooMany(children, seen, limit))
        }
    }

    @Test fun `a long list that fits is still read`() {
        assertFalse(tooMany(999, 1, 1000))
        assertTrue(tooMany(1000, 1, 1000))
    }
}
