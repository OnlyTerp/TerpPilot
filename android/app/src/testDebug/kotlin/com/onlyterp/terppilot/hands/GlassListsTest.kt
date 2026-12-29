package com.onlyterp.terppilot.hands

import android.R.id.*
import android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD as BACK
import android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD as ON
import org.junit.Assert.*
import org.junit.Test
import terp.core.Box
import terp.core.Way

class GlassListsTest {
    private fun list(height: Int, vararg offers: Int, role: String = "android.view.View", top: Int = 0) =
        Scrolls(offers.toSet(), role, Box(0, top, 1080, top + height))
    private fun meant(way: Way, vararg lists: Scrolls) = meant(lists.toList(), way) { it }
    private fun onward(way: Way, list: Scrolls, vararg lists: Scrolls) = onward(lists.toList(), list, way) { it }

    // The home screen's own code offers this for its pages.
    private val drawer = list(4000, ON, BACK, accessibilityActionPageLeft, accessibilityActionPageRight)
    private val names = list(3900, ON, BACK, accessibilityActionScrollUp, accessibilityActionScrollDown, role = "androidx.recyclerview.widget.RecyclerView")
    private val older = list(3900, ON, BACK, role = "androidx.recyclerview.widget.RecyclerView")
    private val pager = list(4000, ON, BACK, role = "androidx.viewpager.widget.ViewPager")

    @Test fun `an app drawer in pages turns its pages for sideways and for down`() {
        assertEquals(accessibilityActionPageRight, meant(Way.RIGHT, drawer)!!.action(Way.RIGHT))
        assertEquals(accessibilityActionPageLeft, meant(Way.LEFT, drawer)!!.action(Way.LEFT))
        assertEquals(ON, meant(Way.DOWN, drawer)!!.action(Way.DOWN))
        assertEquals(BACK, meant(Way.UP, drawer)!!.action(Way.UP))
    }

    @Test fun `where writing runs from right to left the next page is on the left`() {
        val first = list(4000, ON, accessibilityActionPageLeft)
        assertEquals(accessibilityActionPageLeft, first.action(Way.LEFT))
        assertEquals(ON, first.action(Way.DOWN))
    }

    @Test fun `an app drawer that is one long list moves down and not sideways`() {
        assertEquals(accessibilityActionScrollDown, meant(Way.DOWN, names)!!.action(Way.DOWN))
        assertNull(meant(Way.RIGHT, names)!!.action(Way.RIGHT))
        assertNull(meant(Way.LEFT, names)!!.action(Way.LEFT))
    }

    @Test fun `down moves the list and not the bigger pages that hold it`() {
        for (pages in listOf(drawer, pager)) for (inner in listOf(names, older)) {
            for (way in listOf(Way.DOWN, Way.UP, Way.TOP, Way.BOTTOM)) assertSame(inner, meant(way, pages, inner))
            for (way in listOf(Way.LEFT, Way.RIGHT)) assertSame(pages, meant(way, inner, pages))
        }
    }

    @Test fun `at the end of the list the pages do not turn instead`() {
        val end = list(3900, BACK, accessibilityActionScrollUp)
        assertSame(end, meant(Way.DOWN, pager, end))
        assertNull(end.action(Way.DOWN))
        assertNull(onward(Way.DOWN, end, pager, drawer, end))
        assertEquals(accessibilityActionScrollUp, end.action(Way.UP))
    }

    @Test fun `a heading that folds away does not hide the list below it`() {
        // Android's own settings: the page scrolls until its title is folded away, and the list inside does the rest.
        val open = list(2274, ON, accessibilityActionScrollDown, role = "android.widget.ScrollView", top = 63)
        val folded = list(2274, BACK, accessibilityActionScrollUp, role = "android.widget.ScrollView", top = 63)
        val fresh = list(1804, ON, accessibilityActionScrollDown, top = 533)
        val ended = list(1804, BACK, accessibilityActionScrollUp, top = 533)
        for (page in listOf(open, folded)) for (way in listOf(Way.DOWN, Way.UP, Way.TOP, Way.BOTTOM)) assertSame(fresh, meant(way, page, fresh))
        assertSame(fresh, onward(Way.DOWN, fresh, folded, fresh))
        assertSame(fresh, onward(Way.DOWN, folded, folded, fresh))
        assertSame(folded, onward(Way.TOP, fresh, folded, fresh))
        assertSame(open, onward(Way.BOTTOM, ended, open, ended))
        assertNull(onward(Way.DOWN, ended, folded, ended))
    }

    @Test fun `a small box inside a page is not the page, and the list beside it is no way on`() {
        val page = list(2000, ON, BACK, accessibilityActionScrollDown)
        val terms = list(500, ON, accessibilityActionScrollDown, top = 300)
        assertSame(page, meant(Way.DOWN, page, terms))
        val ended = list(1000, BACK, accessibilityActionScrollUp)
        val beside = list(900, ON, accessibilityActionScrollDown, top = 1000)
        assertSame(ended, meant(Way.DOWN, ended, beside))
        assertNull(onward(Way.DOWN, ended, ended, beside))
    }

    @Test fun `a list that says nothing of its direction goes on as before`() {
        assertEquals(ON, meant(Way.RIGHT, older)!!.action(Way.RIGHT))
        assertEquals(BACK, meant(Way.TOP, older)!!.action(Way.TOP))
        assertSame(older, meant(Way.DOWN, list(10, ON), older))
        assertNull(meant(Way.DOWN))
    }

    @Test fun `a strip of pictures moves sideways and the bigger list stays`() {
        val strip = list(300, ON, accessibilityActionScrollRight, role = "android.widget.HorizontalScrollView")
        assertSame(strip, meant(Way.RIGHT, names, strip))
        assertSame(strip, meant(Way.RIGHT, older, strip))
        assertSame(names, meant(Way.DOWN, names, strip))
    }
}
