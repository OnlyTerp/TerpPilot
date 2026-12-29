package com.onlyterp.terppilot.draw

import android.accessibilityservice.AccessibilityServiceInfo
import android.app.KeyguardManager
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioManager
import android.os.SystemClock
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.accessibility.AccessibilityManager
import android.view.WindowManager.LayoutParams
import android.view.inspector.WindowInspector
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.bubble.Board
import com.onlyterp.terppilot.bubble.Board.Speech
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.draw.Stage.Hand
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import org.robolectric.Shadows.shadowOf
import terp.core.*
import terp.core.Asked.*
import kotlin.coroutines.Continuation
import kotlin.coroutines.intrinsics.suspendCoroutineUninterceptedOrReturn

/** The question in its real window over a real session: every way of saying yes, at every size. [ChecksTest] runs them, so that "--prove" does, too. */
abstract class CardTests {
    private val send = Asked(Deed.SEND, "Send", App("Messages", MESSAGES), to = listOf(Who("Priya")), body = "I am ten minutes late.")
    private val letter = send.copy(body = "I am ten minutes late. " + "I will bring the tickets, the blue umbrella and the book that Mia left in the car. ".repeat(4).trim())
    private val long = send.copy(body = List(12) { "I will bring the tickets, the blue umbrella and the book that Mia left in the car." }.joinToString(" "))

    private fun phone(look: Look = Look(), speaks: Boolean = false, act: Hand.() -> Unit) = Stage.use(Scene("Card", settings = Settings.All(welcomed = true, speaks = speaks)), look) {
        try { act() } finally { app.session.reset(); Stage.settle() }
    }

    private fun Any.field(name: String) = javaClass.getDeclaredField(name).apply { isAccessible = true }
    /** A request runs and holds this up. What comes back is what the pilot gets. */
    private fun Hand.asks(asked: Asked? = send): Deferred<Boolean> {
        val session = app.session
        val me = Job()
        for (name in listOf("work", "running")) session.field(name).set(session, me)
        val old = session.view.value.question
        val ask = Session::class.java.getDeclaredMethod("ask", Event.Hold::class.java, Continuation::class.java).apply { isAccessible = true }
        val reply = CoroutineScope(Dispatchers.Default).async { suspendCoroutineUninterceptedOrReturn<Boolean> { ask.invoke(session, Event.Hold("Press “Send” in Messages?", asked = asked), it) } }
        for (i in 0 until 200) if (session.view.value.question.let { it == null || it === old }) Thread.sleep(5)
        Stage.settle(); Stage.settle()
        return reply
    }
    private fun Deferred<Boolean>.waits() { Thread.sleep(20); assertTrue("somebody answered", isActive) }
    private fun Deferred<Boolean>.now() = runBlocking { withTimeout(3000) { await() } }

    /** Would the session take a yes now? A spoken one needs this as well. */
    private val Hand.open: Boolean get() {
        val pending = app.session.field("pending").get(app.session)
        val pages = pending.field("pages").get(pending) as Shown?
        return pages == null || pages.all
    }
    private val card get() = WindowInspector.getGlobalWindowViews().filterIsInstance<CardWindow>().single()
    private val root get() = card.all().filterIsInstance<ViewRootForTest>().single()
    private fun Hand.node(name: Int): SemanticsNode? = app.getString(name).let { words -> root.semanticsOwner.getAllSemanticsNodes(true)
        .find { it.layoutInfo.isPlaced && SemanticsActions.OnClick in it.config && it.config.getOrNull(SemanticsProperties.Text)?.any { text -> text.text == words } == true } }
    private fun Hand.yes() = node(S.bubble_yes_send)
    private val SemanticsNode.awake get() = SemanticsProperties.Disabled !in config

    private fun CardWindow.finger(action: Int, at: SemanticsNode, down: Long, flags: Int = 0) = finger(action, at.boundsInWindow.center, down, flags)
    private fun CardWindow.finger(action: Int, spot: androidx.compose.ui.geometry.Offset, down: Long, flags: Int = 0) {
        val event = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, 1, arrayOf(MotionEvent.PointerProperties()),
            arrayOf(MotionEvent.PointerCoords().apply { x = spot.x; y = spot.y; pressure = 1f; size = 1f }), 0, 0, 1f, 1f, 0, 0, 0, flags)
        dispatchTouchEvent(event)
        event.recycle()
    }
    private fun press(at: SemanticsNode, flags: Int = 0) = press(at.boundsInWindow.center, flags)
    private fun press(at: androidx.compose.ui.geometry.Offset, flags: Int = 0) {
        val down = SystemClock.uptimeMillis()
        card.finger(MotionEvent.ACTION_DOWN, at, down, flags)
        shadowOf(android.os.Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(60))
        card.finger(MotionEvent.ACTION_UP, at, down, flags)
        Stage.settle()
    }

    @Test fun `yes sleeps when the question comes, wakes up at every size, and a finger can press it`() {
        for ((wide, high) in listOf(280 to 653, 360 to 780, 412 to 915, 800 to 330, 840 to 900)) for (text in listOf(1f, 2f)) phone(Look(wide, high, text = text)) {
            val name = "$wide × $high at $text"
            val reply = asks()
            assertFalse(name, open)
            pass(2000)
            assertTrue(name, open)
            val yes = yes()
            assertTrue(name, yes != null && yes.awake)
            val screen = app.resources.displayMetrics
            val at = place(card).let { yes!!.boundsInWindow.translate(it.x.toFloat(), it.y.toFloat()) }
            assertTrue("$name: $at", at.left >= 0 && at.top >= 0 && at.right <= screen.widthPixels && at.bottom <= screen.heightPixels)
            press(yes!!)
            assertTrue(name, reply.now())
        }
    }

    @Test fun `a press counts only if it begins after yes woke up`() = phone {
        val reply = asks()
        assertFalse(yes()!!.awake)
        press(yes()!!)
        reply.waits()
        // Down while it sleeps, up when it is awake.
        bubble.conceal(1); bubble.conceal(0)
        Stage.settle()
        assertFalse(yes()!!.awake)
        val down = SystemClock.uptimeMillis()
        card.finger(MotionEvent.ACTION_DOWN, yes()!!, down)
        pass(2500)
        assertTrue(yes()!!.awake)
        card.finger(MotionEvent.ACTION_UP, yes()!!, down)
        Stage.settle()
        reply.waits()
        press(yes()!!)
        assertTrue(reply.now())
    }

    @Test fun `a screen reader and a key go through the same gate`() {
        phone {
            val reply = asks()
            yes()!!.config[SemanticsActions.OnClick].action!!()
            reply.waits()
            pass(2500)
            val order = SemanticsProperties.TraversalIndex
            assertTrue(node(S.bubble_no_send)!!.config[order] < yes()!!.config[order])
            yes()!!.config[SemanticsActions.OnClick].action!!()
            assertTrue(reply.now())
        }
        phone {
            fun key(code: Int) { for (action in listOf(KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP)) card.dispatchKeyEvent(KeyEvent(action, code)); shadowOf(android.os.Looper.getMainLooper()).idle() }
            fun reached() = yes()!!.config.getOrNull(SemanticsProperties.Focused) == true
            val reply = asks()
            // Compose gives a button the focus only when somebody uses keys, and Android says so.
            card.viewTreeObserver.run { javaClass.getDeclaredMethod("dispatchOnTouchModeChanged", Boolean::class.java).apply { isAccessible = true }.invoke(this, false) }
            card.requestFocus()
            // Drawing takes time of its own, so yes can wake up while the keys go round.
            var slept = 0
            repeat(12) { key(KeyEvent.KEYCODE_TAB); if (yes()!!.awake) return@repeat; slept++; assertFalse("no key gets to a yes that sleeps", reached()) }
            assertTrue("once round all of it: $slept", slept > 4)
            pass(2500)
            repeat(12) { if (!reached()) key(KeyEvent.KEYCODE_TAB) }
            assertTrue(reached())
            key(KeyEvent.KEYCODE_ENTER)
            assertTrue(reply.now())
        }
    }

    @Test fun `on several pages yes is on the last one, for every way`() = phone(Look(360, 780, text = 2f)) {
        val reply = asks(long)
        var turns = 0
        while (node(S.bubble_next) != null) {
            val spoken = card.contentDescription.toString()
            assertTrue(spoken, spoken.startsWith("Page ") && long.body !in spoken)
            assertEquals(spoken, turns == 0, "Priya" in spoken && "Messages" in spoken)
            assertTrue("the page does not turn", turns < 30)
            assertFalse(open)
            assertNull(yes())
            pass(2500)
            assertFalse("page ${turns + 1} is not all of it", open)
            app.session.answer(app.session.view.value.question!!, true)
            reply.waits()
            tap(S.bubble_next)
            turns++
        }
        assertTrue(turns > 1)
        assertFalse(open)
        pass(2500)
        assertTrue(open)
        tap(S.bubble_previous)
        assertFalse(open)
        pass(2500)
        assertFalse(open)
        tap(S.bubble_next); pass(2500)
        press(yes()!!)
        assertTrue(reply.now())
    }

    // The ring inside of the card, where the bubble has no place outside

    private val Hand.board get() = bubble.field("board").get(bubble) as Board
    /** A screen reader is on. [says]: it speaks just now, so the microphone waits. */
    private fun Hand.reader(on: Boolean, says: Boolean = false) {
        shadowOf(app.getSystemService(AccessibilityManager::class.java)).run {
            setEnabled(on); setTouchExplorationEnabled(on)
            setEnabledAccessibilityServiceList(if (on) listOf(AccessibilityServiceInfo()) else emptyList())
        }
        shadowOf(app.getSystemService(AudioManager::class.java)).setActivePlaybackConfigurationsFor(
            if (says) listOf(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_ACCESSIBILITY).build()) else emptyList())
    }
    private fun until(ms: Long, what: () -> Boolean): Boolean {
        val end = System.nanoTime() + ms * 1_000_000
        while (System.nanoTime() < end) { Stage.settle(); if (what()) return true; Thread.sleep(20) }
        return false
    }
    /** All of it was read out: for the session and for the bubble. */
    private fun Hand.wasRead() {
        val pending = app.session.field("pending").get(app.session)
        pending.field("read").setBoolean(pending, true)
        readOut()
    }
    private val rooms = listOf(Look(280, 653, text = 2f, bold = true), Look(360, 780, text = 2f), Look(640, 330, text = 2f), Look(280, 653), Look(360, 780, text = 2f, language = "ar"))
    /** On its last page, in a card that takes the place of the bubble. */
    private fun inside(look: Look, asked: Asked, act: Hand.(Deferred<Boolean>) -> Unit) = phone(look, speaks = true) {
        reader(true)
        try {
            val reply = asks(asked)
            while (there(S.bubble_next)) tap(S.bubble_next)
            pass(2500)
            assertTrue("$look: the test itself, the bubble has a place", WindowInspector.getGlobalWindowViews().none { it is BubbleButton && it.isShown })
            act(reply)
        } finally { reader(false) }
    }
    private val order = SemanticsProperties.TraversalIndex
    /** What a screen reader finds for the voice, by its place among the buttons. */
    private fun voice() = root.semanticsOwner.getAllSemanticsNodes(true).filter { it.layoutInfo.isPlaced && it.config.getOrNull(order) == 3.5f }
    private fun SemanticsNode.names() = config.getOrNull(SemanticsProperties.ContentDescription) ?: config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text }
    /** Presses on the ring itself, not on the words beside it. */
    private fun Hand.ring(look: Look, name: Int, state: Int?, colour: Int, flags: Int = 0) {
        val it = voice().single()
        val words = (bubble.field("words").get(bubble) as android.content.Context)
        assertEquals("$look", listOf(words.getString(name)), it.names())
        assertEquals("$look", Role.Button, it.config[SemanticsProperties.Role])
        assertEquals("$look", state?.let(words::getString), it.config.getOrNull(SemanticsProperties.StateDescription))
        assertFalse("$look", SemanticsProperties.Disabled in it.config)
        val unit = app.resources.displayMetrics.density
        val box = it.boundsInWindow
        assertTrue("$look: $box", box.width >= 48 * unit - 1 && box.height >= 48 * unit - 1)
        val right = look.language == "ar"
        val shot = Stage.shot(card)
        fun at(dp: Float) = shot.getPixel((if (right) box.right - dp * unit else box.left + dp * unit).toInt(), box.center.y.toInt())
        assertEquals("$look: the ring", colour to Tones.deep.toArgb(), at(1f) to at(5f))
        shot.recycle()
        val spot = androidx.compose.ui.geometry.Offset(if (right) box.right - 24 * unit else box.left + 24 * unit, box.center.y)
        press(spot, flags)
    }

    @Test fun `the ring in the card is a button that does what the bubble does, and answers nothing by itself`() {
        val amber = Tones.night.ask.toArgb()
        for (look in rooms) for (asked in listOf(send, letter)) if (asked === letter || look.width == 800 || look.bold) {
            inside(look, asked) { reply ->
                // A screen reader reads the question out only when it is asked to.
                assertEquals("$look", Speech.READ, board.speech)
                val heard = mutableListOf<String>()
                val listens = CoroutineScope(Dispatchers.Unconfined).launch { app.voice.current.collect { it?.let { heard += it.text } } }
                ring(look, S.bubble_read, null, amber)
                assertTrue("$look: the ring does nothing", until(3000) { heard.isNotEmpty() })
                assertSame("$look", app.session.view.value.question, heard.single())
                listens.cancel()
                reply.waits()
            }
            inside(look, asked) { reply ->
                wasRead()
                assertEquals("$look", Speech.READY, board.speech)
                assertTrue("$look: the card moved", yes()!!.awake)
                reader(true, says = true)
                ring(look, S.bubble_answer, null, amber)
                assertTrue("$look: the ring does nothing", until(3000) { board.speech == Speech.HEARS && app.ears.waiting.value })
                assertTrue("$look: the card moved", yes()!!.awake)
                ring(look, S.bubble_finish, S.bubble_listening, Tones.lime.toArgb())
                assertTrue("$look: it goes on listening", until(3000) { !app.ears.listening.value })
                assertTrue("$look: the card moved", yes()!!.awake)
                reply.waits()
                press(yes()!!)
                assertTrue("$look", reply.now())
            }
        }
    }

    @Test fun `a touch on the ring through something else does nothing`() = inside(rooms[0], send) { reply ->
        wasRead()
        reader(true, says = true)
        ring(rooms[0], S.bubble_answer, null, Tones.night.ask.toArgb(), MotionEvent.FLAG_WINDOW_IS_OBSCURED)
        assertFalse(until(700) { app.ears.listening.value })
        assertFalse(open)
        reply.waits()
    }

    @Test fun `with a voice the pages still hold every word once, and only the last has a yes and the voice`() {
        val counted = send.copy(body = (1..70).joinToString(" ") { "word$it" })
        for (look in rooms) phone(look, speaks = true) {
            reader(true)
            try {
                val reply = asks(counted)
                val seen = mutableListOf<Int>()
                fun read() { seen += Regex("word(\\d+)").findAll(card.contentDescription.toString().replace(Regex("(?<=[a-z\\d])\n(?=\\d)"), "")).map { it.groupValues[1].toInt() } }
                var turns = 0
                while (there(S.bubble_next)) {
                    read()
                    pass(2500)
                    assertFalse("$look", open)
                    assertFalse("$look: too early", board.speech.on)
                    assertEquals("$look", emptyList<SemanticsNode>(), voice().filter { SemanticsActions.OnClick in it.config && SemanticsProperties.Disabled !in it.config })
                    board.speak(); Stage.settle()
                    assertNull("$look", app.voice.current.value)
                    tap(S.bubble_next); turns++
                }
                read()
                assertTrue("$look: $turns", turns > 0)
                assertEquals("$look", (1..70).toList(), seen)
                pass(2500)
                assertTrue("$look", open && board.speech == Speech.READ)
                reply.waits()
            } finally { reader(false) }
        }
    }

    /** It takes these 8.5 seconds. */
    @Test fun `a reader that goes on speaking keeps the microphone shut, and the question stays unanswered`() = inside(rooms[0], letter) { reply ->
        wasRead()
        reader(true, says = true)
        val question = app.session.view.value.question
        ring(rooms[0], S.bubble_answer, null, Tones.night.ask.toArgb())
        assertTrue(until(3000) { app.ears.listening.value })
        assertTrue(until(15_000) { assertFalse(app.ears.opened.value); !app.ears.listening.value })
        assertNull(generateSequence { shadowOf(app as android.app.Application).nextStartedService }.find { "Listening" in it.component?.className.orEmpty() })
        assertEquals(PhoneText.READER_SPEAKS.english, app.session.view.value.answer)
        assertSame(question, app.session.view.value.question)
        reply.waits()
        // It says so, and the same press tries again.
        assertEquals(listOf(app.getString(S.bubble_reader)), voice().single().names())
        assertEquals(LiveRegionMode.Polite, voice().single().config[SemanticsProperties.LiveRegion])
        assertTrue(yes()!!.awake)
        ring(rooms[0], S.bubble_reader, null, Tones.night.ask.toArgb())
        assertTrue(until(3000) { app.ears.listening.value })
        tap(S.bubble_no_send)
        assertFalse(reply.now())
    }

    @Test fun `a turned phone cuts the question anew, and yes sleeps again`() = phone {
        val reply = asks(long)
        repeat(30) { if (node(S.bubble_next) != null) tap(S.bubble_next) }
        pass(2500)
        assertTrue(open)
        Stage.set(Look(800, 330))
        app.sendBroadcast(Intent(Intent.ACTION_CONFIGURATION_CHANGED)); Stage.settle()
        assertFalse(open)
        pass(2500)
        assertFalse("it starts on the first page", open)
        assertNotNull(node(S.bubble_next))
        reply.waits()
    }

    @Test fun `it sleeps again after it was away for a picture`() = phone {
        val reply = asks()
        pass(2500)
        bubble.conceal(1)
        assertTrue(WindowInspector.getGlobalWindowViews().none { it is CardWindow })
        bubble.conceal(0)
        assertFalse(open)
        press(yes()!!)
        reply.waits()
        pass(2500)
        assertTrue(open)
    }

    @Test fun `a touch through something else shuts it, and all of it has to be seen again`() = phone {
        val reply = asks()
        pass(2500)
        press(yes()!!, MotionEvent.FLAG_WINDOW_IS_OBSCURED)
        reply.waits()
        assertFalse(open)
        pass(2500)
        assertFalse(open)
        press(yes()!!, MotionEvent.FLAG_WINDOW_IS_PARTIALLY_OBSCURED)
        reply.waits()
        press(node(S.bubble_yes_send)!!)
        reply.waits()
        pass(2500)
        press(yes()!!)
        assertTrue(reply.now())
    }

    @Test fun `the button of an old card approves nothing`() = phone {
        val first = asks()
        pass(2500)
        val old = yes()!!.config[SemanticsActions.OnClick].action!!
        app.session.answer(app.session.view.value.question!!, false)
        assertFalse(first.now())
        val second = asks()
        pass(2500)
        old(); Stage.settle()
        second.waits()
        tap(S.bubble_no_send)
        assertFalse(second.now())
    }

    @Test fun `a locked phone takes no yes`() = phone {
        val reply = asks()
        pass(2500)
        val yes = yes()!!.config[SemanticsActions.OnClick].action!!
        shadowOf(app.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(true)
        yes(); Stage.settle()
        reply.waits()
        shadowOf(app.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(false)
    }

    @Test fun `showing the app ends the question`() {
        phone {
            val reply = asks()
            pass(2500)
            val yes = yes()!!.config[SemanticsActions.OnClick].action!!
            tap(S.bubble_show_app)
            yes()
            assertFalse(reply.now())
        }
        phone {
            // Core can't say who gets it: no yes, and the person does it in the app.
            val reply = asks(send.copy(unknown = setOf(Part.WHO)))
            pass(2500)
            assertNull(yes())
            assertNotNull(node(S.bubble_no_send))
            tap(app.getString(S.bubble_finish_in, "Messages"))
            assertTrue(reply.now())
        }
    }

    @Test fun `nobody can take a picture of a question or type into it, and it is one window`() = phone {
        val reply = asks()
        val flags = (card.layoutParams as LayoutParams).flags
        assertEquals(LayoutParams.FLAG_SECURE, flags and LayoutParams.FLAG_SECURE)
        assertEquals(LayoutParams.FLAG_NOT_FOCUSABLE, flags and LayoutParams.FLAG_NOT_FOCUSABLE)
        val spoken = card.contentDescription.toString()
        assertTrue(spoken, "Priya" in spoken && "Messages" in spoken && send.body in spoken)
        reply.waits()
    }

    @Test fun `keys reach the menu and the way back from the trial`() {
        for (name in listOf("BubbleControls", "BubbleSetupDone")) {
            val scene = bubbleScenes.single { it.name == name }
            Stage.use(scene, Look()) {
                show(scene.view)
                scene.then(this)
                val window = card
                assertEquals(name, 0, (window.layoutParams as LayoutParams).flags and LayoutParams.FLAG_NOT_FOCUSABLE)
                assertTrue(window.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ESCAPE)))
                assertTrue(window.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ESCAPE)))
                Stage.settle()
                assertFalse(window.isAttachedToWindow)
            }
        }
    }

    @Test fun `a short phone has a visible exit and stop outside the scrolling menu`() {
        val scene = bubbleScenes.single { it.name == "BubbleControlsWorking" }
        for (look in listOf(Look(800, 330, text = 2f, language = "de"), Look(280, 653, text = 2f))) Stage.use(scene, look) {
            show(scene.view); scene.then(this)
            val close = node(S.close)!!.boundsInWindow
            val stop = node(S.stop)!!.boundsInWindow
            val unit = app.resources.displayMetrics.density
            assertTrue(close.height >= 48 * unit - 1 && stop.height >= 56 * unit - 1)
            // On its side they stand beside each other.
            assertTrue(if (look.width == 800) close.right <= stop.left else close.bottom <= stop.top)
            assertTrue(maxOf(close.bottom, stop.bottom) <= card.height)
        }
    }

    @Test fun `each question control has one spoken label whether it shows words or an icon`() {
        for (look in listOf(Look(), Look(800, 330, text = 2f))) phone(look) {
            val reply = asks(long)
            val buttons = root.semanticsOwner.getAllSemanticsNodes(true).filter { it.layoutInfo.isPlaced && SemanticsActions.OnClick in it.config }
            val names = buttons.flatMap { node ->
                node.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() + node.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text }
            }
            for (id in listOf(S.bubble_show_app, S.bubble_next, S.bubble_no_send)) {
                val label = app.getString(id)
                assertEquals("$look: $label in $names", 1, names.count { it == label })
            }
            tap(S.bubble_show_app)
            assertFalse(reply.now())
        }
    }

    @Test fun `yes says once more what it is for, as soon as it can be pressed`() = phone {
        val reply = asks()
        fun state() = yes()!!.config[SemanticsProperties.StateDescription]
        assertEquals(app.getString(S.bubble_moment), state())
        pass(2000)
        val told = state()
        assertTrue(told, app.getString(S.bubble_ask_send) in told && "Priya" in told && "Messages" in told)
        assertFalse(told, send.body in told)
        press(yes()!!)
        assertTrue(reply.now())
    }

    @Test fun `a page repeats the action before the names and message on its way to the last page`() = phone(Look(800, 330, text = 2f)) {
        val reply = asks(send.copy(body = long.body.take(300)))
        var pages = 0
        do {
            val page = card.contentDescription.toString()
            val heading = app.getString(S.bubble_ask_send)
            assertTrue(page, page.startsWith("Page ${++pages} of "))
            if (pages == 1 || !there(S.bubble_next))
                assertTrue(page, page.indexOf(heading) in 1 until page.indexOf("Priya") && page.indexOf("Priya") < page.indexOf("Messages"))
            else assertFalse(page, "Priya" in page || "Messages" in page)
            assertTrue("no exit: $page", there(S.bubble_show_app))
            assertTrue("short no: $page", node(S.bubble_no_send)!!.boundsInWindow.height >= 48 * app.resources.displayMetrics.density - 1)
            if (!there(S.bubble_next)) break
            assertNull("early yes: $page", yes())
            assertFalse("early gate: $page", open)
            assertTrue("turns: $page", pages < 30)
            tap(S.bubble_next)
        } while (true)
        assertTrue("no next: ${card.contentDescription}", pages > 1)
        assertFalse("no instant approval", open)
        pass(2500)
        assertTrue("the gate stayed shut: ${card.contentDescription}", open)
        assertTrue("no yes: ${card.contentDescription}", there(S.bubble_yes_send))
        tap(S.bubble_show_app)
        assertFalse("exit approved", reply.now())
    }

    @Test fun listeningLeavesRoomForTheAppAndBothActions() {
        val scene = bubbleScenes.single { it.name == "BubbleListening" }
        for (lang in listOf("de", "ar")) Stage.use(scene, Look(800, 330, text = 2f, language = lang)) {
            show(scene.view)
            val unit = app.resources.displayMetrics.density
            assertTrue(card.width <= 520 * unit + 1)
            for (label in listOf(S.cancel, S.bubble_done)) {
                val at = node(label)!!.boundsInWindow
                assertTrue(at.height >= 48 * unit - 1 && at.bottom <= card.height)
            }
        }
    }

    @Test fun twoClicksFromOnePageCannotSkipTheFollowingPage() = phone(Look(360, 780, text = 2f)) {
        val reply = asks(long)
        val advance = node(S.bubble_next)!!.config[SemanticsActions.OnClick].action!!
        advance()
        advance()
        Stage.settle()
        assertTrue(card.contentDescription.toString().startsWith("Page 2 of "))
        assertFalse(open)
        tap(S.bubble_no_send)
        assertFalse(reply.now())
    }

    @Test fun excessiveDetailNeverOffersTouchOrSpeechApproval() = phone(Look(280, 653, text = 2f)) {
        val reply = asks(send.copy(body = long.body.repeat(3)))
        pass(2500)
        assertFalse(open)
        assertNull(yes())
        assertFalse(there(S.bubble_next))
        assertTrue(there(S.bubble_no_send))
        app.session.answer(app.session.view.value.question!!, true)
        reply.waits()
        tap(app.getString(S.bubble_finish_in, "Messages"))
        assertFalse(reply.now())
    }

    @Test fun warningIsVisibleAndAnnouncedWithoutLosingThePage() = phone(Look(360, 780, text = 2f)) {
        val reply = asks(long)
        tap(S.bubble_next)
        fun warnings() = root.semanticsOwner.getAllSemanticsNodes(false).filter { node ->
            node.layoutInfo.isPlaced && node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == app.getString(S.bubble_minute) } == true
        }
        assertTrue(warnings().isEmpty())
        pass(122_000); Stage.settle()
        val warning = warnings().single()
        assertEquals(LiveRegionMode.Assertive, warning.config[SemanticsProperties.LiveRegion])
        assertTrue(warning.boundsInWindow.height > 0)
        assertTrue(card.contentDescription.toString().startsWith("Page 2 of "))
        tap(S.bubble_next)
        assertTrue(warnings().isEmpty())
        tap(S.bubble_no_send)
        assertFalse(reply.now())
    }

    @Test fun coveredWithoutWindowEvidenceStaysClosed() = phone {
        val reply = asks()
        covered()
        tap(S.brain_check_again)
        pass(2500)
        assertFalse(open)
        assertFalse(yes()!!.awake)
        reply.waits()
        tap(S.bubble_no_send)
        assertFalse(reply.now())
    }

    @Test fun fallbackStartsWithTheReason() = phone {
        val reply = asks(long.copy(body = long.body.repeat(15)))
        assertEquals(app.getString(S.bubble_cant_fit), card.contentDescription)
        assertNull(yes())
        tap(S.bubble_no_send)
        assertFalse(reply.now())
    }

    @Test fun stopHasVisibleWordsEvenWhenTheFullNameIsOnlySpoken() {
        for (look in listOf(Look(), Look(280, 653, text = 2f), Look(800, 330, text = 2f))) phone(look) {
            val reply = asks()
            val exit = root.semanticsOwner.getAllSemanticsNodes(true).single {
                it.layoutInfo.isPlaced && it.config.getOrNull(SemanticsProperties.ContentDescription)?.contains(app.getString(S.bubble_show_app)) == true
            }
            val unit = app.resources.displayMetrics.density
            assertTrue(exit.boundsInWindow.height >= 48 * unit - 1)
            val bounds = exit.boundsInWindow
            val bitmap = Stage.shot(card)
            val ink = (bounds.left.toInt() until bounds.right.toInt()).count { x ->
                (bounds.top.toInt() until bounds.bottom.toInt()).any { y ->
                    val pixel = bitmap.getPixel(x, y)
                    android.graphics.Color.green(pixel) > 180 && android.graphics.Color.blue(pixel) < 130
                }
            }
            assertTrue("sign alone at $look", ink > 24 * unit)
            tap(S.bubble_show_app)
            assertFalse(reply.now())
        }
    }

    @Test fun `a long draft paints letters inside the field and review keeps every character`() {
        val scene = bubbleScenes.single { it.name == "BubbleTypingLong" }
        for (look in listOf(Look(), Look(280, 653, text = 2f), Look(800, 330, text = 2f, language = "de"))) Stage.use(scene, look) {
            show(scene.view); scene.then(this)
            fun nodes() = root.semanticsOwner.getAllSemanticsNodes(true).filter { it.layoutInfo.isPlaced }
            val field = nodes().single { SemanticsActions.SetText in it.config }
            val area = field.boundsInWindow
            val unit = app.resources.displayMetrics.density
            val bitmap = Stage.shot(card)
            // Exclude the border, cursor and clear button. An empty field can still have a full semantics value.
            val ink = (area.top.toInt() + 8 until area.bottom.toInt() - 8).sumOf { y ->
                (area.left.toInt() + 8 until area.right.toInt() - (52 * unit).toInt()).count { x ->
                    val color = bitmap.getPixel(x, y)
                    android.graphics.Color.red(color) > 200 && android.graphics.Color.blue(color) > 200
                }
            }
            assertTrue("$look: $ink", ink > 0)
            tap(S.bubble_review)
            assertTrue(nodes().any { it.config.getOrNull(SemanticsProperties.Text)?.any { text -> text.text == fullDraft } == true })
            assertTrue(there(S.cancel))
            tap(S.bubble_edit)
            assertEquals(fullDraft, app.session.bubbleDraft.value)
        }
    }
}
