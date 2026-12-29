package com.onlyterp.terppilot.ui

import com.onlyterp.terppilot.menuTags
import com.onlyterp.terppilot.supportedMenu
import com.onlyterp.terppilot.voice.Pack
import com.onlyterp.terppilot.voice.SpeechPacks
import com.onlyterp.terppilot.voice.speechPacks
import org.junit.Assert.*
import org.junit.Test
import org.w3c.dom.Element
import terp.core.*
import java.io.File
import java.util.Locale
import javax.xml.parsers.DocumentBuilderFactory

class LookPagesTest {
    private val res = File("src/main/res")
    private fun elements(path: String, tag: String): List<Element> {
        val nodes = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(File(res, path)).getElementsByTagName(tag)
        return (0 until nodes.length).map { nodes.item(it) as Element }
    }
    private fun word(name: String) = elements("values/strings_look.xml", "string").single { it.getAttribute("name") == name }.textContent.replace("\\n", "\n")

    @Test fun reportOnlyContainsDeviceFactsPermissionsBrainKindAndFailureCodes() {
        val private = "Ask Priya at mia@example.com, 192.168.1.20, Tom, private-key, screen contents"
        val saved = Settings.All(brain = Settings.BrainKind.ADDRESS, address = "https://example.com", model = private, voiceAddress = "https://example.com")
        val entries = listOf(Status.ANSWER, Status.ERROR, Status.STOPPED, Status.FAIL, Status.UNPROVEN, Status.DECLINED, Status.DONE).map {
            History.Entry(123456789, private, it, private, listOf(private), private)
        }
        val report = Report("0.1.0", "16", "Example", "Phone", true, false, true, false, false, saved.brain, troubleCodes(entries))
        val text = report.text(word("look_report_text"), "On", "Off", "None", "Server", "Claude")
        assertEquals("TerpPilot 0.1.0\nAndroid 16\nPhone: Example Phone\n\nAccessibility: On\nMicrophone: Off\nNotifications: On\n" +
            "Change system settings: Off\nDo Not Disturb access: Off\n\nBrain (AI model): Server\nRecent trouble codes: ERROR, FAIL, UNPROVEN", text)
        assertTrue(troubleCodes(emptyList()).isEmpty())
        assertEquals(5, troubleCodes(entries + entries).size)
    }

    @Test fun languageListMatchesAndroidAndEveryResourceFolder() {
        val folders = res.listFiles()!!.filter { it.isDirectory && it.name.matches(Regex("values-[a-z]{2}(-r[A-Z]{2})?")) }
            .map { it.name.removePrefix("values-").replace("-r", "-").let { tag -> if (tag == "in") "id" else tag } } + "en"
        assertEquals(folders.sorted(), menuTags.sorted())
        assertEquals(menuTags, elements("xml/menus.xml", "locale").map { it.getAttribute("android:name") })
        assertNull(supportedMenu(Locale.forLanguageTag("fi")))
        assertEquals(Locale.GERMANY, supportedMenu(Locale.GERMANY))
    }

    @Test fun findByNativeAndTranslatedNamesAndIgnoreAccents() {
        assertTrue(matchesLanguage("de", "Deutsch", Locale.ENGLISH))
        assertTrue(matchesLanguage("de", "german", Locale.ENGLISH))
        assertTrue(matchesLanguage("es", " espanol ", Locale.FRENCH))
        assertTrue(matchesLanguage("fr", "FRANZ", Locale.GERMANY))
        assertFalse(matchesLanguage("ar", "xyz", Locale.ENGLISH))
    }

    @Test fun recogniserDistinguishesOnlineFromInstalledAndPending() {
        fun state(tag: String, local: Boolean = true) =
            speechPacks(tag, local, listOf("en-AU"), listOf("it"), listOf("de-DE", "it"), listOf("fr")).state
        assertEquals(Pack.READY, state("en"))
        assertEquals(Pack.UNAVAILABLE, state("en-US"))
        assertEquals(Pack.PENDING, state("it"))
        assertEquals(Pack.DOWNLOAD, state("de"))
        assertEquals(Pack.UNAVAILABLE, state("fr"))
        assertEquals(Pack.READY, state("fr", false))
        assertEquals(Pack.SETTINGS, speechPacks("de", true, emptyList(), emptyList(), emptyList(), emptyList()).state)
        // Android is asked for a download in the words of its own list.
        assertEquals(SpeechPacks(Pack.DOWNLOAD, "cmn-Hans-CN", listOf("cmn-Hans-CN")), speechPacks("zh-CN", true, emptyList(), emptyList(), listOf("cmn-Hans-CN"), emptyList()))
        assertEquals("de_DE", speechPacks("de-DE", true, emptyList(), emptyList(), listOf("en-US", "de_DE"), emptyList()).tag)
    }

    @Test fun aPackWithoutACountryAlsoFitsARegionalChoice() {
        for ((language, region) in listOf("pt" to "pt-BR", "en" to "en-AU")) {
            assertEquals(Pack.READY, speechPacks(region, true, listOf(language), emptyList(), emptyList(), emptyList()).state)
            assertEquals(SpeechPacks(Pack.DOWNLOAD, region, listOf(region)), speechPacks(language, true, emptyList(), emptyList(), listOf(region), emptyList()))
        }
    }

    @Test fun privateAppsAreLastEvenForDamagedDataAndSurviveEveryEarlierFailure() {
        val order = listOf("history", "notes", "routines", "keys", "settings", "offline-voice", "model-servers", "preferences", "look", "closed-next", "closed")
        for (failAt in order + "none") {
            val saved = MemoryStore()
            order.forEach { saved.write(it, "damaged") }
            val removed = mutableListOf<String>()
            val store = object : Store by saved {
                override fun delete(name: String) {
                    if (name == failAt) throw Trouble("Storage unavailable")
                    removed.add(name)
                    saved.delete(name)
                }
            }
            val outcome = runCatching { eraseSaved(store, { store.delete("keys") }, { store.delete("preferences") }) }
            assertEquals(failAt, failAt == "none", outcome.isSuccess)
            assertEquals(order.takeWhile { it != failAt }, removed)
            assertEquals(if (outcome.isSuccess) null else "damaged", saved.read("closed"))
        }
    }

    // The calculator under the name it has in each language.
    private val calculators = listOf("Calculator", "Rechner", "Calculadora", "Calculatrice", "Calcolatrice", "Rekenmachine", "Kalkulator", "Kalkylator",
        "Lommeregner", "Hesap Makinesi", "Калькулятор", "電卓", "계산기", "计算器", "الحاسبة", "कैलकुलेटर", "Máy tính")
    private val apps = (listOf("Maps", "My Files", "Voice Recorder") + calculators).mapIndexed { i, name -> AppInfo(name, "example.app$i") }

    private fun understood(text: String): Boolean {
        val move = Reflexes.read(text, if ("this chat" in text) Sample("Message") else Sample("Name"), apps)
        return move is Move.Do || move is Move.Tell || move == Move.Undo || move == Move.Stop || move == Move.Numbers || Reflexes.pick(text, 4) != null
    }

    @Test fun examplesAreRequestsUnderstoodByCore() {
        val examples = elements("values/strings_look.xml", "item").map { it.textContent } + word("look_stop")
        // File categories are recognised by PilotDestinationTest when Files is open.
        assertEquals(emptyList<String>(), examples.filterNot(::understood) - setOf("Open Downloads", "Show recent files"))
    }

    /** The two notes under them are only in English. */
    @Test fun examplesThatOnlyOpenAnAppStandInNoTranslation() {
        val only = listOf("Take a photo", "Open stopwatch")
        assertTrue(elements("values/strings_look.xml", "item").map { it.textContent }.containsAll(only))
        for (folder in res.listFiles()!!.filter { File(it, "strings_look.xml").exists() && it.name != "values" })
            assertTrue(folder.name, elements("${folder.name}/strings_look.xml", "item").none { it.textContent in only })
    }

    /** Nobody without a brain may read an example that then needs one. */
    @Test fun examplesOfEveryLanguageAreUnderstoodInThatLanguage() {
        val unknown = res.listFiles()!!.filter { it.name.startsWith("values-") && File(it, "strings_look.xml").exists() }.sorted().flatMap { folder ->
            val file = "${folder.name}/strings_look.xml"
            val stop = elements(file, "string").single { it.getAttribute("name") == "look_stop" }.textContent
            val examples = elements(file, "item").map { it.textContent } + offered(folder.name)
            examples.map { it.replace("\\'", "'") }.filterNot(::understood).map { "${folder.name}: $it" } +
                listOf("${folder.name}: $stop does not stop").filter { Reflexes.read(stop, Sample("Name"), apps) != Move.Stop }
        }
        assertTrue(unknown.joinToString("\n", "\n"), unknown.isEmpty())
    }

    /** The requests that Home and the first start offer to somebody without a brain. */
    private fun offered(folder: String) = listOf("strings_home.xml", "strings_setup.xml").filter { File(res, "$folder/$it").exists() }
        .flatMap { elements("$folder/$it", "string") }.filter { Regex("home_try_(short|off).|setup_try_(timer|sum)").matches(it.getAttribute("name")) }
        .map { it.textContent }

    @Test fun whatHomeAndTheFirstStartOfferNeedsNoBrain() {
        val examples = offered("values")
        assertEquals(12, examples.size)
        assertEquals(emptyList<String>(), examples.filterNot(::understood))
    }

    private class Sample(field: String) : Screen {
        override val app = "Practice"
        override val pack = "example.practice"
        override val title = app
        override val key = 1
        override val rows = listOf(Row(1, Kind.BUTTON, "Settings"), Row(2, Kind.FIELD, field), Row(3, Kind.BUTTON, "Send"), Row(4, Kind.CHECKBOX, "Dark mode", selected = false))
        override fun read() = error("Unexpected read")
        override fun press(row: Row) = error("Unexpected press")
        override fun hold(row: Row) = error("Unexpected hold")
        override fun set(row: Row, value: String, add: Boolean) = error("Unexpected set")
        override fun type(text: String) = error("Unexpected typing")
        override fun scroll(way: Way, row: Row?) = error("Unexpected scroll")
        override fun key(key: PhoneKey) = error("Unexpected key")
        override fun tap(x: Int, y: Int, long: Boolean) = error("Unexpected tap")
        override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) = error("Unexpected swipe")
    }
}
