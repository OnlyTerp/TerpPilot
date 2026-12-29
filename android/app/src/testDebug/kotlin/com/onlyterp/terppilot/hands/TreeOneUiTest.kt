package com.onlyterp.terppilot.hands

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.*

/** A control made of plain values. */
@Suppress("DEPRECATION")
private class Made(private val role: String, private val words: String?, private val box: Box, private val inner: List<Made>,
    private val code: String?, private val pressed: Boolean, private val scrolls: Boolean, private val field: Boolean, private val hint: String?,
    private val password: Boolean, private val visible: Boolean, private val about: String? = null, private val pack: String? = null) : AccessibilityNodeInfo() {
    override fun getClassName(): CharSequence = role
    override fun getText(): CharSequence? = words
    override fun getContentDescription(): CharSequence? = about
    override fun getPackageName(): CharSequence? = pack
    override fun getStateDescription(): CharSequence? = null
    override fun getHintText(): CharSequence? = hint
    override fun getViewIdResourceName() = code
    override fun getChildCount() = inner.size
    var fetched = 0
    override fun getChild(index: Int): AccessibilityNodeInfo { fetched++; return inner[index] }
    override fun getLabeledBy(): AccessibilityNodeInfo? = null
    override fun getRangeInfo(): RangeInfo? = null
    override fun getInputType() = 0
    override fun getTextSelectionStart() = -1
    override fun getTextSelectionEnd() = -1
    override fun isPassword() = password
    override fun isShowingHintText() = false
    override fun isEditable() = field
    override fun isMultiLine() = false
    override fun isClickable() = pressed
    override fun isLongClickable() = false
    override fun isCheckable() = false
    override fun isChecked() = false
    override fun isSelected() = false
    override fun isScrollable() = scrolls
    override fun isEnabled() = true
    override fun isFocused() = false
    override fun isVisibleToUser() = visible
    override fun getBoundsInScreen(out: Rect) { out.left = box.left; out.top = box.top; out.right = box.right; out.bottom = box.bottom }
    override fun equals(other: Any?) = this === other
    override fun hashCode() = System.identityHashCode(this)
}

/** Whole windows as they would look on One UI. The words and names in them are made up, the places are those of a screen of 1440 by 3120. */
class TreeOneUiTest {
    private val whole = Box(0, 0, 1440, 3120)
    private fun made(role: String, words: String?, box: Box, vararg inner: Made, code: String? = null, pressed: Boolean = false,
        scrolls: Boolean = false, field: Boolean = false, hint: String? = null, password: Boolean = false, visible: Boolean = true,
        about: String? = null, pack: String? = null) =
        Made(role, words, box, inner.toList(), code, pressed, scrolls, field, hint, password, visible, about, pack)
    private fun text(words: String, box: Box) = made("android.widget.TextView", words, box)
    private fun button(words: String, box: Box) = made("android.widget.Button", words, box, pressed = true)
    private fun line(words: String, top: Int, left: Int = 0, right: Int = 1440) = Box(left, top, right, top + 200).let {
        made("android.widget.LinearLayout", null, it, text(words, it), pressed = true)
    }
    private fun pane(layer: Int, box: Box = whole, type: Int = TYPE_APPLICATION, focused: Boolean = false) =
        Pane(layer, type, layer, box, focused, focused)

    private val page = Page("App", "App", "", false, null)
    private fun read(root: Made, here: Pane, vararg others: Pane, over: Boolean = false, part: Box = whole): Tree {
        val tree = Tree(Numbers(), true) { 0 }
        assertNull(tree.read(root, here, others.toList() + here, part, over, page))
        assertFalse(tree.partial)
        return tree
    }
    private val Tree.names get() = targets.map { it.row.name }

    private val behind = pane(1)
    private val small = Box(120, 500, 1320, 2100)

    private fun chat(vararg more: Made) = made("android.widget.FrameLayout", null, small,
        made("androidx.recyclerview.widget.RecyclerView", null, Box(120, 700, 1320, 1900),
            text("Are you coming on Friday?", Box(150, 720, 1200, 800)), scrolls = true),
        made("android.widget.EditText", "", Box(150, 1920, 1000, 2080), field = true, hint = "Message"), *more)

    @Test fun `a chat in a pop-up window is read to its edges`() {
        val tree = read(chat(button("No", Box(150, 820, 400, 900)), text("Behind", Box(150, 2200, 1200, 2300))), pane(5, small, focused = true), behind)
        assertFalse("Behind" in tree.names)
        assertTrue("Are you coming on Friday?" in tree.names && "No" in tree.names && "Message" in tree.names)
    }

    @Test fun `a box is called what stands inside it, and only as a hint`() {
        fun box(top: Int, words: String, vararg inner: Made) = made("android.widget.EditText", words, Box(120, top, 1300, top + 200), *inner, field = true)
        val company = box(500, "", text("Company", Box(150, 540, 500, 600)))
        val phone = box(800, "5550100", text("Phone (Mobile)", Box(150, 800, 500, 850)), made("android.view.View", null, Box(150, 860, 200, 900)))
        val echo = box(1100, "hello", text("hello", Box(150, 1140, 500, 1200)), button("Clear", Box(1200, 1140, 1290, 1200)))
        val rows = read(made("android.widget.FrameLayout", null, whole, company, phone, echo), pane(1, focused = true)).targets.map { it.row }.filter { it.kind == Kind.FIELD }
        assertEquals(listOf("Company", "Phone (Mobile)", ""), rows.map { it.hint })
        assertEquals(listOf("", "", ""), rows.map { it.label })
        assertEquals(listOf("", "5550100", "hello"), rows.map { it.value })
    }

    @Test fun `Google's address book says the words and the name of a box together`() {
        fun box(words: String, about: String?, pack: String) = read(made("android.widget.FrameLayout", null, whole,
            made("android.widget.EditText", words, Box(120, 500, 1300, 700), field = true, about = about, pack = pack)), pane(1, focused = true)).targets.single { it.row.kind == Kind.FIELD }
        val google = "com.google.android.contacts"
        for ((words, value) in listOf("Pebble, Last name" to "Pebble", "Smith, Jr., Last name" to "Smith, Jr.", ", Last name" to "")) {
            val target = box(words, words, google)
            assertEquals("Last name", target.row.label)
            assertEquals(value, target.row.value)
            assertEquals(value, target.node.value())
        }
        // Anywhere else, and where the two differ, it is what somebody wrote.
        for ((about, pack) in listOf("See you at 5, Mira" to "com.example.chat", "Message" to google, null to google))
            assertEquals("See you at 5, Mira", box("See you at 5, Mira", about, pack).row.value)
    }

    @Test fun `what calls itself a dialog is one`() {
        val title = made("android.widget.TextView", "Block Priya?", Box(150, 520, 1290, 600), code = "android:id/alertTitle")
        assertTrue(read(chat(title), pane(5, small, focused = true)).dialog)
        assertFalse(read(chat(), pane(5, small, focused = true)).dialog)
    }

    @Test fun `quick settings on the right are read without what lies beside them`() {
        val half = Box(432, 0, 1440, 2200)
        val tiles = (0..5).map { button("Tile $it", Box(460, 300 + it * 200, 1400, 480 + it * 200)) }
        val panel = made("android.widget.FrameLayout", null, whole, *tiles.toTypedArray(), text("Priya wrote to you", Box(20, 300, 420, 400)))
        val tree = read(panel, pane(30, half, TYPE_SYSTEM, true), behind)
        assertEquals((0..5).map { "Tile $it" }, tree.names)
    }

    @Test fun `a search box at the bottom is listed last and nothing else is lost`() {
        val list = made("androidx.recyclerview.widget.RecyclerView", null, whole,
            line("Connections", 400), line("Display", 700), line("Battery", 2820), scrolls = true)
        val search = made("android.widget.EditText", "", Box(60, 2800, 1380, 2960), field = true, hint = "Search settings")
        val root = made("android.widget.FrameLayout", null, whole, search, list)
        val settings = pane(1, focused = true)
        assertEquals(setOf("Connections", "Display", "Battery", "Search settings"), read(root, settings).names.filter { it.isNotEmpty() }.toSet())
        // With the keyboard open the box has moved up, and what is behind the keys is not on the screen.
        val moved = made("android.widget.FrameLayout", null, whole, list, made("android.widget.EditText", "", Box(60, 1780, 1380, 1940), field = true, hint = "Search settings"))
        val keys = pane(20, Box(0, 1950, 1440, 3120), TYPE_INPUT_METHOD)
        val names = read(moved, settings, keys).names
        assertFalse("Battery" in names)
        assertTrue("Display" in names && "Search settings" in names)
        val floating = pane(20, Box(200, 2300, 1240, 3000), TYPE_INPUT_METHOD)
        assertTrue("Battery" in read(moved, settings, floating).names)
    }

    @Test fun `of an app drawer in pages only the page on the screen is listed`() {
        fun page(left: Int, vararg apps: String) = made("android.view.ViewGroup", null, Box(left, 200, left + 1440, 2700),
            *apps.mapIndexed { i, name -> made("android.widget.TextView", name, Box(left + 100 + i * 400, 400, left + 400 + i * 400, 700), pressed = true) }.toTypedArray())
        val drawer = made("android.view.ViewGroup", null, Box(0, 200, 1440, 2700), page(0, "Camera", "Clock"), page(1440, "Gallery"), scrolls = true)
        val home = made("android.view.ViewGroup", null, whole, made("android.widget.TextView", "Phone", Box(100, 2800, 400, 3000), pressed = true, visible = false))
        val names = read(made("android.widget.FrameLayout", null, whole, home, drawer), pane(1, focused = true)).names
        assertTrue("Camera" in names && "Clock" in names)
        assertFalse("Gallery" in names || "Phone" in names)
    }

    @Test fun `a password in a pop-up window stays unread`() {
        val login = made("android.widget.FrameLayout", null, small, made("android.widget.EditText", "Never", Box(150, 900, 1290, 1050), field = true, password = true),
            button("Go on", Box(150, 1100, 1290, 1250)))
        val tree = read(login, pane(5, small, focused = true), behind)
        assertTrue(tree.secret)
        assertTrue(tree.targets.any { it.row.secret && it.row.value.isEmpty() })
        assertFalse(tree.targets.any { "Never" in it.row.toString() })
    }

    @Test fun `a dialog behind the keyboard keeps all its words where the buttons stand beside the keys`() {
        val wide = Box(0, 0, 3120, 1440)
        val keys = pane(20, Box(0, 700, 2940, 1440), TYPE_INPUT_METHOD)
        val bar = pane(41, Box(2940, 0, 3120, 1440), TYPE_SYSTEM)
        val words = "Example will be able to delete your files"
        val low = text(words, Box(200, 900, 2700, 1000))
        val top = text("Give a name", Box(200, 200, 2700, 300))
        fun names(over: Boolean, front: Box = wide, vararg inner: Made) =
            read(made("android.widget.FrameLayout", null, wide, *inner), pane(5, front, focused = true), keys, bar, over = over, part = wide).names
        assertEquals(listOf("Give a name"), names(false, wide, top, low))
        assertEquals(listOf("Give a name", words), names(true, wide, top, low))
        // A dialog that covers its app completely is known only by what is in it.
        val title = made("android.widget.TextView", "Example", Box(200, 50, 2700, 150), code = "android:id/alertTitle")
        assertEquals(listOf("Example", "Give a name", words), names(false, wide, top, low, title))
        // Where the keyboard reaches both sides it has always covered the words.
        assertEquals(listOf("Give a name"), names(true, Box(0, 0, 2940, 1440), top, low))
    }

    @Test fun `a list too long to finish is given up before a single child is fetched`() {
        fun quick(count: Int): Pair<Made, Tree> {
            val list = made("android.widget.ListView", null, whole,
                *(1..count).map { text("Line $it", Box(0, it, 1440, it + 1)) }.toTypedArray(), scrolls = true)
            val tree = Tree(Numbers(), false) { 0 }
            val here = pane(1, focused = true)
            assertNull(tree.read(list, here, listOf(here), whole, false, page))
            return list to tree
        }
        val (long, given) = quick(1000)
        assertTrue(given.partial)
        assertTrue(given.targets.isEmpty())
        assertEquals(0, long.fetched)
        val (fits, done) = quick(999)
        assertFalse(done.partial)
        assertEquals(999, fits.fetched)
        assertEquals((1..999).map { "Line $it" }, done.names.filter { it.isNotEmpty() })
    }
}
