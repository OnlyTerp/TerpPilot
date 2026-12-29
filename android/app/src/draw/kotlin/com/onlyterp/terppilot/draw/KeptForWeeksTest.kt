package com.onlyterp.terppilot.draw

import android.app.LocaleManager
import android.content.Context
import android.content.Intent
import android.os.LocaleList
import android.view.inspector.WindowInspector
import androidx.lifecycle.ViewModelProvider
import com.onlyterp.terppilot.BrainAnswer
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.Board
import com.onlyterp.terppilot.bubble.BubbleButton
import com.onlyterp.terppilot.bubble.HOUR
import com.onlyterp.terppilot.data.FileStore
import com.onlyterp.terppilot.handOverMenus
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.ui.Rotation
import java.io.File
import java.security.Provider
import java.security.Security
import java.time.LocalTime
import java.time.ZoneOffset
import java.util.TimeZone
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowToast
import terp.core.*
import terp.core.History.Entry

/** What is saved, on a phone that is used for weeks: files break, the clock and the country change, the storage is full, and in the end everything is deleted. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class KeptForWeeksTest {
    private val app get() = Terp.here
    private val small = Look(dpi = 160)
    private val called = "Call Priya"
    private fun file(name: String) = File(app.noBackupFilesDir, "terp-$name")
    private fun request(ago: Long) = Entry(System.currentTimeMillis() - ago, called, Status.DONE, "Called.", emptyList())
    private fun at(page: Page, what: String = "", act: Acting<*>.() -> Unit) {
        val it = Acting.page(page, what)
        try { it.act() } finally { it.close() }
    }

    /** Neither can be read, and the first start begins again. */
    private fun breaks() {
        app.look.change { it.copy(step = 0) }
        app.store.write("settings", "damaged")
        file("history").writeBytes(byteArrayOf(-1, -2))
    }

    @Before fun start() { Stage.set(small); Stage.clock() }

    @Test fun `settings that broke make nothing louder and take nothing along`() {
        app.settings.all = Settings.All(welcomed = true, speaks = false, historyDays = 1)
        app.history.add(request(HOUR))
        val saved = file("history").readBytes()
        app.store.write("settings", "damaged")
        at(Page.Home) {
            wait(S.phone_read_failed)
            tap(S.setup_later)
            wait(S.home_type)
            assertNull("only once", says(S.phone_read_failed))
        }
        assertEquals(Settings.All(welcomed = true, speaks = false, historyDays = 1), app.settings.all)
        assertEquals(called, app.history.all.single().said)

        // Now the phone can't read the history either.
        breaks()
        at(Page.Home) {
            tap(S.setup_later)
            wait(S.lists_history_broken)
            assertTrue(app.settings.damaged)
            assertEquals(2, file("history").length())
            back()
            wait(S.setup_later)
            tap(S.setup_later)
            wait(S.lists_history_broken)
            file("history").writeBytes(saved)
            tap(S.lists_retry)
            wait(S.home_type)
            assertNull(says(S.lists_history_broken))
        }
        assertEquals(1, app.settings.all.historyDays)
        assertEquals(called, app.history.all.single().said)

        // It never can again, and the person decides to do without it.
        breaks()
        at(Page.Home) {
            tap(S.setup_later)
            tap(S.lists_retry)
            assertTrue(file("history").exists())
            tap(S.lists_history_delete)
            tap(S.lists_delete)
            tap(S.setup_later)
            wait(S.home_type)
        }
        assertFalse(app.settings.damaged)
        assertTrue(app.settings.all.welcomed)
        assertEquals(emptyList<Entry>(), app.history.read())
    }

    @Test fun `turning during deletion still clears drafts and opens setup`() {
        val before = Security.getProvider("AndroidKeyStore")
        if (before == null) Security.addProvider(Vault())
        try {
            app.settings.all = Settings.All(welcomed = true)
            app.lastAnswer.value = BrainAnswer(1000, true, 500)
            at(Page.RoutineEdit) {
                wait(S.lists_new)
                type("Morning tea")
                tap(S.settings); tap(S.settings_help_setup); tap(S.look_delete_all)
                val kept = ViewModelProvider(control.get())[Rotation::class.java]
                assertTrue(kept.typed.isNotEmpty())
                synchronized(app.store) {
                    tap(S.look_delete)
                    turn()
                    wait(S.look_deleting)
                }
                wait(S.setup_later)
                assertTrue(kept.words.isEmpty() && kept.typed.isEmpty())
                assertNull(app.lastAnswer.value)
                turn()
                wait(S.setup_later)
            }
        } finally { if (before == null) Security.removeProvider("AndroidKeyStore") }
    }

    @Test fun `deleting everything leaves nothing`() {
        val before = Security.getProvider("AndroidKeyStore")
        if (before == null) Security.addProvider(Vault())
        try {
            Stage.use(Scene("", settings = Settings.All(welcomed = true, speaks = false, model = "Priya")), small) {
                app.history.add(request(HOUR))
                app.notes.add("Priya likes tea")
                app.routines.save(Routines.Routine(called, listOf(called)))
                app.look.change { it.copy(hidden = setOf("com.example.Priya"), menus = "de") }
                for (name in listOf("closed", Closed.DRAFT, "keys", "offline-voice")) app.store.write(name, "Priya")
                val choices = listOf("bubble", "permission_requests", "widgets").map { app.getSharedPreferences(it, Context.MODE_PRIVATE) }
                for (it in choices) assertTrue(it.edit().putString("Priya", "Priya").commit())
                val kept = app.dataDir.walk().filter { it.isFile && "Priya" in it.readText() }.map { it.name }.toSet()
                assertEquals("$kept", 9 + choices.size, kept.size)
                val board = bubble.javaClass.getDeclaredField("board").apply { isAccessible = true }.get(bubble) as Board
                board.draft.value = "Text Priya"
                board.resume(called)
                at(Page.Help, "delete") {
                    tap(S.look_delete)
                    wait(S.setup_later)
                }
                assertEquals(emptyList<String>(), app.dataDir.walk().filter { it.isFile && "Priya" in it.readText() }.map { it.name }.toList())
                assertEquals(emptyList<String>(), app.noBackupFilesDir.list().orEmpty().filter { it.startsWith("terp") })
                for (it in choices) assertEquals(emptySet<String>(), it.all.keys - "tile")
                assertEquals("", app.session.bubbleDraft.value)
                assertNull(board.open)
                board.resume("Open Maps")
                board.submit()
                assertEquals("", board.draft.value)
            }
        } finally { if (before == null) Security.removeProvider("AndroidKeyStore") }
    }

    @Test fun `a private list that was only being checked is gone after the next start`() {
        app.closed.add(Closed.Shut("Bank", "com.example.bank"))
        val saved = app.store.read("closed")
        app.store.write(Closed.DRAFT, "Priya")
        FileStore(app).tidy()
        assertNull(app.store.read(Closed.DRAFT))
        assertEquals(saved, app.store.read("closed"))
    }

    /** Robolectric has no safe place for keys. */
    class Vault : Provider("AndroidKeyStore", 1.0, "") { init { put("KeyStore.AndroidKeyStore", Empty::class.java.name) } }
    class Empty : java.security.KeyStoreSpi() {
        override fun engineGetKey(alias: String?, password: CharArray?) = null
        override fun engineGetCertificateChain(alias: String?) = null
        override fun engineGetCertificate(alias: String?) = null
        override fun engineGetCreationDate(alias: String?) = null
        override fun engineSetKeyEntry(alias: String?, key: java.security.Key?, password: CharArray?, chain: Array<out java.security.cert.Certificate>?) = Unit
        override fun engineSetKeyEntry(alias: String?, key: ByteArray?, chain: Array<out java.security.cert.Certificate>?) = Unit
        override fun engineSetCertificateEntry(alias: String?, cert: java.security.cert.Certificate?) = Unit
        override fun engineDeleteEntry(alias: String?) = Unit
        override fun engineAliases() = java.util.Collections.emptyEnumeration<String>()
        override fun engineContainsAlias(alias: String?) = false
        override fun engineSize() = 0
        override fun engineIsKeyEntry(alias: String?) = false
        override fun engineIsCertificateEntry(alias: String?) = false
        override fun engineGetCertificateAlias(cert: java.security.cert.Certificate?) = null
        override fun engineStore(stream: java.io.OutputStream?, password: CharArray?) = Unit
        override fun engineLoad(stream: java.io.InputStream?, password: CharArray?) = Unit
    }

    @Test fun `a side and an hour that can not be saved count until the app ends`() {
        val old = app.getSharedPreferences("bubble", Context.MODE_PRIVATE)
        val look = file("look")
        try {
            // Nothing can take the place of a folder that isn't empty.
            Stage.use(Scene("", settings = Settings.All(welcomed = true, speaks = false), fill = {
                old.edit().putBoolean("right", false).commit()
                look.delete(); File(look, "full").mkdirs()
            }), small) {
                assertFalse("the page shows what the bubble does", app.look.all.right)
                assertFalse("the old place is the only one that has it", old.getBoolean("right", true))
                hold(); tap(S.bubble_hide)
                assertTrue(app.look.all.away > System.currentTimeMillis())
                assertEquals(app.getString(S.failed), ShadowToast.getTextOfLatestToast())
                look.deleteRecursively()
                bubble.showAgain()
                assertFalse(terp.core.Look(app.store).all.right)
                assertEquals(0L, terp.core.Look(app.store).all.away)
            }
        } finally { look.deleteRecursively(); old.edit().clear().commit() }
    }

    @Test fun `the bubble comes back on time even if the phone slept for most of the hour`() = Stage.use(Scene("Sleep"), small) {
        fun visible() = WindowInspector.getGlobalWindowViews().any { it is BubbleButton && it.isShown }
        hold(); tap(S.bubble_hide)
        // Robolectric advances uptime separately from the wall clock. Move the deadline without notifying the app.
        val look = bubble.javaClass.getDeclaredField("look").apply { isAccessible = true }
        fun left(ms: Long) = look.set(bubble, app.look.all.copy(away = System.currentTimeMillis() + ms))
        lock()
        left(60_000)
        unlock()
        assertFalse("the hour isn't over yet", visible())
        left(-1)
        pass(60_000)
        assertTrue("no tap needed", visible())
    }

    @Test fun `the clock and the country change while the app waits`() {
        app.settings.all = Settings.All(welcomed = true)
        app.look.change { it.copy(away = System.currentTimeMillis() + 5 * HOUR) }
        app.sendBroadcast(Intent(Intent.ACTION_TIME_CHANGED)); Stage.settle()
        assertTrue("an hour is the most", app.look.all.away <= System.currentTimeMillis() + HOUR)
        app.look.change { it.copy(away = 0) }

        val zone = TimeZone.getDefault()
        /** Somewhere it is this hour now. */
        fun fly(hour: Int) {
            val there = (hour * 3600 + 1800 - LocalTime.now(ZoneOffset.UTC).toSecondOfDay()).let { if (it < -12 * 3600) it + 86400 else if (it > 12 * 3600) it - 86400 else it }
            TimeZone.setDefault(TimeZone.getTimeZone(ZoneOffset.ofTotalSeconds(there / 60 * 60)))
        }
        try {
            fly(12)
            app.history.add(request(2 * HOUR))
            at(Page.History) {
                wait(S.lists_today)
                val before = texts()
                control.pause(); fly(1); control.resume(); settle()
                wait(S.lists_yesterday)
                assertNull(says(S.lists_today))
                assertEquals("its time is another one, too", 2, (before - texts().toSet()).size)
            }
        } finally { TimeZone.setDefault(zone) }
    }

    /** The app is German, the phone is not. What isn't a page is told in German too. */
    @Test fun `answers come in the language of the app`() {
        val android = app.getSystemService(LocaleManager::class.java)
        try {
            android.applicationLocales = LocaleList.forLanguageTags("de")
            assertEquals("de", app.spoken().resources.configuration.locales[0].language)
            assertEquals("Erledigt", app.spoken().getString(S.home_done))
            val line = Line(Line.Key.CHOOSE_BRAIN)
            assertNotEquals("in German", line.toString(), app.says(line))
        } finally { android.applicationLocales = LocaleList.getEmptyLocaleList() }
        assertEquals("Done", app.spoken().getString(S.home_done))
    }

    @Test fun `the language that was chosen before Android 13 is handed over once`() {
        val android = app.getSystemService(LocaleManager::class.java)
        app.look.change { it.copy(menus = "de") }
        app.handOverMenus()
        assertEquals("de", android.applicationLocales.toLanguageTags())
        android.applicationLocales = LocaleList.getEmptyLocaleList()
        app.handOverMenus()
        assertTrue("like the phone, chosen later in Android", android.applicationLocales.isEmpty)
        // What was chosen in Android already counts.
        app.look.change { it.copy(menus = "de") }
        android.applicationLocales = LocaleList.forLanguageTags("fr")
        app.handOverMenus()
        assertEquals("fr", android.applicationLocales.toLanguageTags())
        assertEquals("", app.look.all.menus)
    }
}
