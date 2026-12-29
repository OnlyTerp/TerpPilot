package com.onlyterp.terppilot.ui

import com.onlyterp.terppilot.R
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import com.onlyterp.terppilot.widgets.Widget
import org.junit.Assert.*
import org.junit.Test
import terp.core.Closed
import terp.core.MemoryStore
import terp.core.Settings

class FindTest {
    // Test the actual English resources, not a second set of aliases.
    private fun texts(folder: String) = File("src/main/res/$folder").listFiles()!!.filter { it.name.startsWith("strings") }.flatMap { file ->
        val strings = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file).getElementsByTagName("string")
        (0 until strings.length).map { index ->
            val tag = strings.item(index)
            tag.attributes.getNamedItem("name").nodeValue to tag.textContent.replace("\\'", "'")
        }
    }.toMap()
    private val names = R.string::class.java.fields.associate { it.getInt(null) to it.name }
    private val english = texts("values")
    private val entries = settingsIndex.map { settingResult(it, "", { id -> english.getValue(names.getValue(id)) }, null) }

    private fun check(query: String, vararg first: String) {
        assertEquals(query, first.toList(), findSettings(query, entries).take(first.size).map { it.setting.id })
    }

    @Test fun searchForRecipients() {
        for (query in listOf("what leaves my phone", "what gets sent", "where does my data go", "privacy", "server"))
            assertTrue(query, findSettings(query, entries).any { it.setting.page == Page.Leaves })
    }

    @Test fun localAndCloudModelsAreEasyToFind() {
        for (query in listOf("LAN", "Tailscale", "Ollama", "LM Studio", "local models", "saved servers")) check(query, "thinking.server")
        for (query in listOf("Primary", "Secondary", "Fast mode")) check(query, "thinking.now")
    }

    @Test fun appAccess() {
        for (q in listOf("App access", "expose apps", "unblock")) check(q, "private.add")
        val local = "This is private."
        val item = terp.core.History.Entry(1, "Open up Spotify", terp.core.Status.FAIL, local, emptyList())
        assertTrue(item.accessHelp(local))
        assertTrue(item.copy(told = "Settings is marked private, so I can’t open it.").accessHelp(local))
        assertFalse(item.copy(status = terp.core.Status.DONE).accessHelp(local))
        assertFalse(item.copy(told = "The phone is locked.").accessHelp(local))
    }

    @Test fun everydayWords() {
        for (q in listOf("assistant", "side key", "corner swipe", "power button", "Samsung")) check(q, "bubble.assistant")
        assertEquals(listOf("asking.private", "bubble.hide"), findSettings("bank", entries).map { it.setting.id })
        for (q in listOf("loud", "quiet")) check(q, "voice.answers", "voice.sounds")
        for (q in listOf("bigger", "small", "Bigger bubble")) check(q, "bubble.size")
        for (q in listOf("can't hear me", "can’t hear me", "mic")) check(q, "permissions.microphone", "voice.local")
        check("delete", "history.clear", "memory.notes")
        for (q in listOf("AI", "key", "GPT", "brain", "thinking")) check(q, "thinking.now")
        for (q in listOf("black", "night")) check(q, "appearance.theme")
        for (q in listOf("floating", "button")) check(q, "bubble.preview")
        check("stop", "sayings.stop", "permissions.access", "bubble.hour")
        check("Turn off the voice", "voice.answers")
        check("Private apps", "asking.private")
        for (q in listOf("Show the bubble", "hide bubble", "turn off bubble", "bubble off")) check(q, "bubble.show")
    }

    /** Forgetting everything is more than forgetting the notes. */
    @Test fun everythingLeadsToDeletingEverything() {
        for (q in listOf("forget everything", "Delete everything")) check(q, "help.delete")
        assertFalse("memory.forget" in findSettings("forget everything", entries).map { it.setting.id })
        check("forget all notes", "memory.forget")
        for (folder in File("src/main/res").listFiles()!!.map { it.name }.filter { Regex("values(-[a-z]{2}(-r[A-Z]{2})?)?").matches(it) && File("src/main/res/$it/strings_settings.xml").exists() }) {
            val here = texts(folder)
            val rows = settingsIndex.map { settingResult(it, "", { id -> names.getValue(id).let { here[it] ?: english.getValue(it) } }, { id -> english.getValue(names.getValue(id)) }) }
            for ((words, row) in listOf("settings_memory_forget" to "help.delete", "look_delete_all" to "help.delete", "leaves_everything" to "memory.forget"))
                assertEquals("$folder ${here.getValue(words)}", row, findSettings(here.getValue(words), rows).first().setting.id)
            assertEquals(folder, "help.delete", findSettings("forget everything", rows).first().setting.id)
        }
    }

    @Test fun everyPageIsFoundByItsTitleInEveryLanguageAndInEnglish() {
        val folders = File("src/main/res").listFiles()!!.map { it.name }.filter { Regex("values-[a-z]{2}(-r[A-Z]{2})?").matches(it) }
        assertEquals(20, folders.size)
        // Not settings, or about one thing that has no place in a list of all settings.
        val others = setOf(Page.Home, Page.Settings, Page.Setup, Page.Routine, Page.RoutineEdit, Page.Request, Page.NewPrivate, Page.WidgetPrivacy)
        assertEquals(Page.entries.toSet() - others, leading.keys)
        val lost = mutableListOf<String>()
        for (folder in folders + "values") {
            val here = texts(folder)
            fun word(id: Int) = names.getValue(id).let { here[it] ?: english.getValue(it) }
            val rows = settingsIndex.map { settingResult(it, "", ::word) { id -> english.getValue(names.getValue(id)) } }
            for ((page, row) in leading) {
                for ((title, most) in listOf(word(page.title) to 3, english.getValue(names.getValue(page.title)) to 6)) {
                    val place = findSettings(title, rows).indexOfFirst { it.setting.id == row }
                    if (place !in 0 until most) lost += "$folder $title: $row is at $place"
                }
            }
        }
        assertEquals("", lost.joinToString("\n"))
    }

    @Test fun titlesOfPagesAreTheOnesThatStandAboveThem() {
        val code = File("src/main/kotlin/com/onlyterp/terppilot/ui").listFiles()!!.filter { it.name != "Pages.kt" }.joinToString("\n") { it.readText() }
        for (page in leading.keys) names.getValue(page.title).let { name -> assertTrue("$page $name", Regex("""(Sheet\(ui, |title = )words\(.*S\.$name\b|-> S\.$name\b""").containsMatchIn(code)) }
    }

    @Test fun englishWordsHelpInAnotherLanguageWithoutChanceHits() {
        val german = texts("values-de")
        val rows = settingsIndex.map { settingResult(it, "", { id -> german.getValue(names.getValue(id)) }) { id -> english.getValue(names.getValue(id)) } }
        fun found(query: String) = findSettings(query, rows).map { it.setting.id }
        assertEquals("bubble.preview", found("Blase").first())
        assertEquals("bubble.preview", found("bubble").first())
        assertTrue("bubble.size" in found("bubble"))
        assertEquals("history.clear", found("clear history").first())
        for (chance in listOf("ubbl", "xyz")) assertEquals(chance, emptyList<String>(), found(chance))
    }

    @Test fun spellingAndCurrentValues() {
        check("  BÁnK ", "asking.private", "bubble.hide")
        check("privaTE   aPps", "asking.private")
        check("BubblE biGG", "bubble.size")
        check("ranspare", "bubble.preview")
        val translated = entries.first().copy(name = "Écran", value = "Café du matin", terms = "téléphone, aperçu")
        for (q in listOf("CAFE", "écran", "MATIN CAFE", "aper", "TELEPHONE")) assertEquals(listOf(translated), findSettings(q, listOf(translated)))
        for (q in listOf("xyz", "  ", "?!", "shark bubble")) assertTrue(findSettings(q, entries).isEmpty())
        assertEquals(entries.size, entries.distinctBy { it.setting.id }.size)
        assertTrue(entries.all { it.name.isNotBlank() && it.terms.isNotBlank() && it.setting.id.startsWith(it.setting.page.name.lowercase() + ".") })
    }

    @Test fun backFromEveryResultLeadsToSettingsIncludingOtherTabs() {
        for (item in settingsIndex) {
            val path = resultPath(item).map { Place.read(it)!! }
            assertEquals(listOf(Page.Home, Page.Settings, item.page), path.map { it.page })
            assertEquals(if (item.id == "language.speech") "speak" else "", path.last().what)
        }
    }

    @Test fun everyResultHasItsPlaceOnAPage() {
        // These two open a page from the top. All others lead to a marked row.
        val whole = setOf("widgets.overview", "routines.list")
        val text = File("src/main/kotlin/com/onlyterp/terppilot/ui").listFiles()!!.filter { it.name != "Find.kt" }.joinToString("\n") { it.readText() }
        // Some rows get their id from the name of a page or a widget.
        val names = (Page.entries.map { it.name } + Widget.entries.map { it.name } + "none").map { it.lowercase() }
        val lost = settingsIndex.map { it.id }.filter { id ->
            val (page, row) = id.split('.')
            id !in whole && "\"$id\"" !in text &&
                !(row in names && Regex("\"$page\\.\\$\\{").containsMatchIn(text)) && !(page in names && "()}.$row\"" in text)
        }
        assertEquals(emptyList<String>(), lost)
    }

    @Test fun repairNoticesRespectTypingAndPriority() {
        val missing = permissions(36, false, true, false, true, disabled = setOf(R.string.notice_channel))
        assertEquals(listOf(Grant.Access, Grant.Notices), repairsFor(missing, false, true, "").map { it.grant })
        assertEquals(Grant.Access, repairsFor(missing, false, false, "permissions.microphone").first().grant)
        assertEquals(Grant.Access, repairsFor(missing, false, false, "permissions.service").first().grant)
        val ready = permissions(36, true, true, true, true)
        assertEquals(Grant.Mic, repairsFor(ready, true, false, "").single().grant)
        assertTrue(repairsFor(ready, false, false, "").isEmpty())
        assertTrue(repairsFor(permissions(36, true, true, false, true), false, true, "").isEmpty())
    }

    @Test fun onlyAUsableServerThatListensIsSetUp() {
        val chosen = Settings.All(nearEars = false, earsAddress = " https://speech.example.com/v1 ")
        assertEquals("speech.example.com", savedEars(chosen))
        for (other in listOf(chosen.copy(nearEars = true), chosen.copy(earsAddress = ""), chosen.copy(earsAddress = "speech"))) assertNull(savedEars(other))
    }

    @Test fun everydayPhrasesAndFillerWords() {
        val fillers = searchFillers(english.getValue("settings_search_fillers"))
        assertTrue(fillers.containsAll(listOf("my", "the", "to", "a")))
        fun find(query: String) = findSettings(query, entries, fillers).map { it.setting.id }
        for (q in listOf("delete my history", "clear my past requests", "delete what I asked", "forget what I said", "clear my history", "forget my history", "delete the history"))
            assertEquals(q, "history.clear", find(q).firstOrNull())
        for ((q, want) in listOf(
            "turn off the microphone" to "permissions.microphone",
            "stop reading aloud" to "voice.answers",
            "make text bigger" to "appearance.text",
            "make the text bigger" to "appearance.text",
            "change language" to "language.menus",
            "change the language" to "language.menus",
            "where does my data go" to "leaves.requests",
            "dark mode" to "appearance.theme",
            "add a widget" to "widgets.overview",
            "add the widget" to "widgets.overview",
            "make the bubble bigger" to "bubble.size",
            "turn off history" to "storage.keep",
            "turn off notifications" to "permissions.notifications",
            "make it quieter" to "voice.answers",
            "too loud" to "voice.answers",
            "stop it hearing me" to "permissions.microphone",
            "stop listening to me" to "permissions.microphone",
            "use my own computer" to "thinking.server",
            "which apps can it not see" to "asking.private",
            "delete what I said" to "history.clear",
            "turn off TerpPilot" to "permissions.service",
            "Auto Blocker" to "help.install",
            "hearing" to "voice.hearing",
        )) assertEquals(q, want, find(q).firstOrNull())
        // Fillers count as absent only alongside another word, never as the only word.
        assertTrue("my alone stays meaningful", "thinking.server" in find("my") && find("my").size < entries.size)
        assertTrue("the alone stays meaningful", "bubble.show" in find("the") && find("the").size < entries.size)
        assertTrue("only fillers never match everything", find("my the").isEmpty())
        assertTrue("unknown word with filler still misses", find("the xyz").isEmpty() && find("my shark").isEmpty())
        assertTrue("the bubble still finds Bubble", "bubble.preview" in find("the bubble"))
    }

    @Test fun widgetPrivacySearchPaths() {
        for ((id, widget) in listOf("widgets.answers" to Widget.Status, "widgets.names" to Widget.Routines)) {
            val item = settingsIndex.single { it.id == id }
            assertEquals(listOf(Place(Page.Home), Place(Page.Settings), Place(Page.Widgets)), resultPath(item, emptyList()).map { Place.read(it)!! })
            assertEquals(listOf(Place(Page.Home), Place(Page.Settings), Place(Page.WidgetPrivacy, "${widget.name}/7")), resultPath(item, listOf(7)).map { Place.read(it)!! })
            assertEquals(listOf(Place(Page.Home), Place(Page.Settings), Place(Page.WidgetPrivacy, "${widget.name}/pick")), resultPath(item, listOf(7, 8)).map { Place.read(it)!! })
        }
    }

    @Test fun hiddenAndPrivateStaySeparate() {
        val store = MemoryStore()
        val closed = Closed(store)
        closed.add(Closed.Shut("Past name", "example.bank"))
        closed.add(Closed.Shut("Diary"))
        closed.add(Closed.Shut("example.com"))
        val apps = listOf(BubbleApp("Test", "com.x8bit.bitwarden"), BubbleApp("New name", "example.bank"), BubbleApp("Maps", "example.maps"),
            BubbleApp("Camera", "example.camera"), BubbleApp("Diary", "example.diary"), BubbleApp("Maps", "example.maps"))
        val rows = bubbleApps(apps, closed, setOf("example.maps", "example.bank"))
        assertEquals(5, rows.size)
        assertEquals("a private app can be chosen too", listOf("Maps", "New name"), rows.take(2).map { it.name })
        assertEquals(setOf("New name", "Test", "Diary"), rows.filter { it.locked }.map { it.name }.toSet())
        assertNull(closed.cover("Maps", "example.maps", ""))
        assertEquals(2, privateCount(closed))
        store.write("closed", "broken")
        assertTrue(bubbleApps(apps, closed, emptySet()).all { it.locked })
        assertEquals(-1, privateCount(closed))
    }
}
