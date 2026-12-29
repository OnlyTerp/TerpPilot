package com.onlyterp.terppilot.draw

import android.app.NotificationManager
import android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS
import android.provider.Settings.EXTRA_CHANNEL_ID
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import org.robolectric.Shadows.shadowOf
import java.net.InetAddress
import java.net.ServerSocket
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/** What a page claims has to be so, and what it offers has to be there. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class TrueWordsTest {
    private val app get() = Terp.here
    private val at = System.currentTimeMillis()
    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close() }
    }
    private fun scene(name: String, act: (Set<String>) -> Unit) {
        var once = false
        Stage.draw(scenes.single { it.name == name }, Look(dpi = 160)) { roots -> if (!once) { once = true
            act(roots.flatMap { it.all() }.filterIsInstance<androidx.compose.ui.platform.ViewRootForTest>().flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }
                .flatMap { node -> node.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } }.toSet()) } }
        assertTrue(once)
    }

    @Test fun everyPageIsRight() {
        for (page in listOf("MindPending", "MindScheduled")) scene(page) { assertTrue(page, app.getString(S.brain_check_again) in it) }
        scene("ListsTwoNames") { assertTrue("Zulu" in it) }
        scene("SetupTalkAbsent") {
            assertFalse("nothing to download", app.getString(S.setup_talk_download) in it)
            assertTrue(app.getString(S.setup_continue) in it && app.getString(S.brain_voice_page) in it)
        }

        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        at(Page.Thinking) {
            wait(S.brain_first)
            val switch = nodes().single { it.config.getOrNull(SemanticsProperties.Role) == Role.Switch }
            assertTrue(SemanticsProperties.Disabled in switch.config)
            tap(S.leaves_choose)
        }

        // A model server first, then a web page at the same address, then one without models.
        var reply = """{"data":[{"id":"small-model"}]}"""
        val first = CountDownLatch(1)
        val second = CountDownLatch(1)
        val waits = ArrayDeque(listOf(first, second))
        val server = ServerSocket(0, 5, InetAddress.getByName("127.0.0.1"))
        thread(isDaemon = true) { while (!server.isClosed) runCatching { server.accept().use { socket ->
            val input = socket.getInputStream().bufferedReader()
            while (input.readLine().orEmpty().isNotEmpty()) Unit
            waits.removeFirstOrNull()?.await(10, TimeUnit.SECONDS)
            val body = reply.encodeToByteArray()
            socket.getOutputStream().apply { write("HTTP/1.1 200 OK\r\nContent-Type: ${if (reply.startsWith("<")) "text/html" else "application/json"}\r\nContent-Length: ${body.size}\r\nConnection: close\r\n\r\n".encodeToByteArray()); write(body); flush() }
        } } }
        app.javaClass.getDeclaredField("keys").apply { isAccessible = true }.set(app, object : Keys { override fun get(name: String): String? = null; override fun set(name: String, key: String?) = Unit })
        at(Page.Server) {
            type("http://127.0.0.1:${server.localPort}/v1"); settle()
            fun look(): Unit { tap(S.brain_models); repeat(4) { settle(1) } }
            tap(S.brain_models)
            type("part", 1)
            first.countDown()
            wait(S.brain_found)
            assertEquals("part", typed().last())
            type("", 1)
            reply = """{"data":[{"id":"another"}]}"""
            tap(S.brain_models)
            type("changed", 1); type("", 1)
            second.countDown()
            wait(addressLabel("another"))
            assertEquals("cleared on purpose", "", typed().last())
            reply = """{"data":[{"id":"small-model"}]}"""
            type("part", 1)
            look()
            assertEquals("keep a name even if it was already there", "part", typed().last())
            type("", 1)
            look()
            assertEquals("small-model", typed().last())
            assertTrue(texts().any { "small" in it })
            reply = "<html>Router</html>"
            look()
            wait(S.brain_web_here)
            assertNull("not a missing answer", says(S.brain_loopback_error))
            assertNull("old names are gone", says(S.brain_found))
            reply = """{"data":[]}"""
            tap(S.brain_again); settle()
            wait(S.brain_no_models)
            server.close()
            look()
            wait(S.brain_loopback_error)
            assertNull(says(S.brain_local_error))
            assertNull(says(S.brain_no_models))
        }

        // The kind of notification that carries Stop is off by itself.
        app.settings.all = Settings.All()
        app.look.change { it.copy(step = 5) }
        val manager = app.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(android.app.NotificationChannel(Notices.WORK, "Work", NotificationManager.IMPORTANCE_NONE))
        at(Page.Setup) {
            tap(S.setup_ready_allow_stop)
            val opened = generateSequence { shadowOf(control.get()).nextStartedActivity }.last()
            assertEquals(ACTION_CHANNEL_NOTIFICATION_SETTINGS, opened.action)
            assertEquals(Notices.WORK, opened.getStringExtra(EXTRA_CHANNEL_ID))
        }
        manager.deleteNotificationChannel(Notices.WORK)

        // An open entry stays open when the filter beside it leaves it out.
        Stage.set(Look(1000, 800, dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        app.history.add(History.Entry(at, "What time is it?", Status.DONE, "It is nine.", emptyList()))
        at(Page.Request, "$at") {
            wait(S.lists_again)
            tap(S.lists_asked)
            assertNotNull(says(S.lists_again))
        }
        // Search tells the model only of the brain in use.
        app.settings.all = Settings.All(welcomed = true, brain = Settings.BrainKind.ANTHROPIC, model = "claude-sonnet-5-6", address = "https://api.openai.com/v1", sees = true)
        at(Page.Settings) {
            tap(S.settings_search)
            type("model")
            assertEquals(texts().toString(), 1, texts().count { it == "claude-sonnet-5-6" })
        }
    }
}
