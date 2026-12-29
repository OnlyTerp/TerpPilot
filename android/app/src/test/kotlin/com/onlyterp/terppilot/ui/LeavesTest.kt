package com.onlyterp.terppilot.ui

import com.onlyterp.terppilot.BrainAnswer
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.level
import com.onlyterp.terppilot.kit.sum
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.Settings.BrainKind.*
import terp.core.brains.AddressProvider

class LeavesTest {
    private val local = Settings.All()
    private val home = "http://192.168.1.20:9000/v1"
    private val away = "https://example.com/v1"
    private val bool = listOf(false, true)

    @Test fun `the clock can go back while a reply gets older`() {
        val answer = BrainAnswer(at = 10_000_000, good = true, since = 3000)
        assertEquals(300_000L, answer.age(303_000))
        assertEquals(300_000L, answer.copy(at = answer.at + 3_600_000).age(303_000))
    }

    @Test fun routes() {
        val choices = listOf(local, local.copy(brain = ADDRESS, model = "example", address = home), local.copy(brain = ADDRESS, model = "example", address = away),
            local.copy(brain = ANTHROPIC)) + AddressProvider.entries.map { local.copy(brain = ADDRESS, model = "example", address = it.address) }
        for (choice in choices) for (api in listOf(30, 31, 33, 34, 35, 36)) for (connected in bool) for (mic in bool)
            for (pictures in bool) for (sees in bool) for (near in bool) for (ears in listOf("", home, away))
                for (speak in bool) for (voice in listOf("", home, away)) {
                    val settings = choice.copy(sees = sees, pictures = pictures, nearEars = near, earsAddress = ears, speaks = speak, voiceAddress = voice)
                    val lines = privacyLines(settings, connected, mic, api)
                    val (request, picture, hearing, answer) = lines.ways
                    assertEquals(listOf(S.leaves_requests, S.leaves_screen, S.leaves_voice, S.leaves_answers), lines.ways.map { it.subject })
                    for (way in lines.ways) assertEquals(way.to != null, way.answer == S.leaves_yes)
                    val brain = choice.brain != NONE && connected
                    val capture = pictures && api >= 34
                    val share = brain && capture && (sees || choice.brain == ANTHROPIC)
                    assertEquals(if (brain) S.leaves_yes else S.leaves_nothing, request.answer)
                    assertEquals(if (share) S.leaves_yes else if (capture) S.leaves_nothing else S.leaves_off, picture.answer)
                    if (share) assertEquals(request.to, picture.to)
                    assertEquals(if (!mic || near && api < 31) S.leaves_off else if (near) S.leaves_nothing else S.leaves_yes, hearing.answer)
                    // "Read it aloud" uses the server even while answers are not read out by themselves.
                    assertEquals(if (voice != "") S.leaves_yes else if (speak) S.leaves_nothing else S.leaves_off, answer.answer)
                    assertEquals(choice.brain != NONE && !connected, lines.waits)
                    assertEquals("asked-for screenshots need no switch", api >= 34, lines.saves)
                    assertEquals(brain, lines.first?.subject == S.leaves_requests)
                    assertEquals(choice.brain == NONE && (near || !mic && ears == "") && voice == "", lines.nothing)
                    assertEquals(!mic && !near && ears != "", lines.mutedServer != null)
                    val speech = !near && mic
                    assertEquals(speech && ears == "", hearing.to?.name == S.leaves_android)
                    assertEquals(speech && ears == "", S.leaves_android_speech in hearing.details)
                    assertEquals(near && mic && connected && api >= 33, S.leaves_hints in hearing.details)
                    if (!mic || near && api < 31) assertTrue(hearing.details.isEmpty())
                    assertEquals(speech && ears != "", S.leaves_recording_language in hearing.details)
                    assertEquals(speech && ears == home, S.leaves_http in hearing.details)
                    assertEquals(voice == home, S.leaves_http in answer.details)
                    assertEquals(voice != "" && speak, S.leaves_read in answer.details)
                    assertEquals(voice != "" && !speak, S.leaves_read_asked in answer.details)
                    assertEquals(choice.address == home, S.leaves_http in request.details)
                    assertEquals(choice.brain != NONE, S.leaves_gets_words in request.details)
                    assertEquals(choice.brain == ANTHROPIC || AddressProvider.at(choice.address) != null, S.leaves_key in request.details)
                    assertEquals(choice.address == away, S.leaves_server_key in request.details)
                    assertEquals(choice.address == AddressProvider.OPENROUTER.address, S.leaves_router in request.details)
                    assertEquals(share || picture.after != null, S.leaves_photo in picture.details)
                    assertEquals(share, lines.pictures == S.leaves_on)
                    assertEquals(listOf(Page.Thinking, Page.Thinking, if (mic) Page.Voice else Page.Permissions, Page.Voice), lines.ways.map { it.page })
                    assertEquals(when {
                        choice.brain == NONE -> S.leaves_later
                        connected -> S.leaves_notes_on
                        else -> S.leaves_notes_off
                    }, lines.memory)
                }
    }

    @Test fun `the phone can mute a microphone that is allowed`() {
        val setting = local.copy(nearEars = false, earsAddress = away)
        val lines = privacyLines(setting, true, true, 36, muted = true)
        assertTrue(lines.muted && lines.recipients.isEmpty())
        assertEquals("example.com", lines.mutedServer?.host)
        assertEquals(Page.Voice, lines.ways[2].page)
        assertEquals("voice.destination", lines.ways[2].ring)
        assertEquals(Page.Permissions, privacyLines(setting, true, false, 36).ways[2].page)
        val row = permissions(36, true, true, true, true, muted = true).single { it.grant == Grant.Mic }
        assertNull(row.route)
        assertEquals(S.settings_blocked, row.state)
    }

    @Test fun savedDestinationsAreNotActiveRequests() {
        val previous = local.copy(address = away)
        val off = privacyLines(previous, true, false, 36)
        assertNull(off.brain)
        assertFalse(off.nothing)
        assertEquals("example.com", off.check?.host)
        val paused = privacyLines(previous.copy(brain = ANTHROPIC), false, true, 36)
        assertTrue(paused.waits)
        assertEquals(S.leaves_anthropic, paused.check?.name)
        assertFalse(paused.nothing)
        assertTrue(paused.recipients.isEmpty())
        val muted = privacyLines(local.copy(nearEars = false, earsAddress = away), true, false, 36)
        assertTrue(muted.recipients.isEmpty())
        assertEquals("example.com", muted.mutedServer?.host)
        assertNull(muted.check)
        assertTrue(privacyLines(local.copy(address = "https://mia@example.com"), true, true, 36).nothing)
    }

    /** A request stops before anything is sent, so no page may say that it goes to the provider. */
    @Test fun withoutItsKeyAProviderGetsNothing() {
        val saved = mutableMapOf<String, String>()
        val keys = object : Keys {
            override fun get(name: String) = saved[name]
            override fun set(name: String, key: String?) { if (key == null) saved.remove(name) else saved[name] = key }
        }
        val choices = AddressProvider.entries.map { local.copy(brain = ADDRESS, model = "example", address = it.address, sees = true, pictures = true) } + local.copy(brain = ANTHROPIC, pictures = true)
        for (choice in choices) for (connected in bool) {
            assertTrue(lacksKey(choice, keys))
            val lines = privacyLines(choice, connected, true, 36, noKey = true)
            assertTrue(lines.keyless && lines.recipients.isEmpty() && lines.nothing)
            assertFalse("Accessibility is not what is missing", lines.waits)
            assertEquals(S.leaves_nothing, lines.ways[0].answer)
            assertEquals(S.leaves_nothing, lines.ways[1].answer)
            assertFalse(S.leaves_key in lines.ways[0].details)
            assertEquals(S.leaves_later, lines.memory)
            assertEquals(S.brain_enter, lines.ways[0].change)
            assertEquals("the field for the key", choice.brainPage, settingsIndex.single { it.id == lines.ways[0].ring }.page)
            assertEquals(choice.brainPage, lines.ways[0].page)
            val slot = if (choice.brain == ANTHROPIC) "anthropic" else choice.addressKey()
            keys.set(slot, " ")
            assertTrue(lacksKey(choice, keys))
            keys.set(slot, "made-up")
            assertFalse(lacksKey(choice, keys))
            keys.set(slot, null)
        }
        // A server of one's own may need none.
        assertFalse(lacksKey(local.copy(brain = ADDRESS, model = "example", address = away), keys))
        assertFalse(lacksKey(local.copy(address = AddressProvider.OPENAI.address), keys))
        assertFalse("no model comes first", privacyLines(local.copy(brain = ADDRESS, address = AddressProvider.OPENAI.address), true, true, 36, noKey = true).keyless)
    }

    @Test fun anInterruptedChangeCannotGiveTheOldModelAnotherAccount() {
        for (kind in listOf(ADDRESS, ANTHROPIC)) {
            val old = local.copy(brain = kind, address = away, model = "first", pictures = true)
            val next = old.copy(model = "second", pictures = false)
            val slot = if (kind == ADDRESS) old.addressKey() else "anthropic"
            val files = MemoryStore()
            Settings(files).all = old
            var account: String? = "Priya"
            val keys = object : Keys {
                override fun get(name: String) = account
                override fun set(name: String, key: String?) { account = key }
            }
            fun broken(why: Exception) = Settings(object : Store by files {
                override fun write(name: String, text: String) {
                    if (account == "Tom") throw why
                    files.write(name, text)
                }
            })
            assertThrows(Trouble::class.java) { saveBrain(broken(Trouble("Full")), keys, next, slot, "Tom") }
            assertEquals(old, Settings(files).all)
            assertEquals("Priya", account)
            assertThrows(InterruptedException::class.java) { saveBrain(broken(InterruptedException()), keys, next, slot, "Tom") }
            assertEquals(NONE, Settings(files).all.brain)
            saveBrain(Settings(files), keys, next, slot, "Tom")
            assertEquals(next, Settings(files).all)
            assertEquals("Tom", account)
        }
    }

    @Test fun recipients() {
        fun lines(s: Settings.All) = privacyLines(s, true, true, 36)
        val own = local.copy(brain = ADDRESS, model = "example", address = home, nearEars = false, earsAddress = away, voiceAddress = "https://voice.example.com/path")
        val three = lines(own)
        assertEquals(listOf("192.168.1.20", "example.com", "voice.example.com"), three.recipients.map { it.host })
        val one = own.copy(sees = true, pictures = true, address = away, voiceAddress = "https://EXAMPLE.com/read")
        assertEquals(listOf("example.com"), lines(one).recipients.map { it.host })
        assertEquals(1, lines(one.copy(address = AddressProvider.OPENAI.address, earsAddress = "https://api.openai.com", voiceAddress = "")).recipients.size)
        assertEquals(listOf("example.com", "voice.example.com"), privacyLines(own, false, true, 36).recipients.map { it.host })
        assertEquals(listOf("192.168.1.20", null, "example.com", "voice.example.com"), three.ways.map { it.to?.host })
        assertEquals(listOf(home, null, away, "https://voice.example.com/path"), three.ways.map { it.to?.address })
        assertEquals("192.168.1.20", lines(own.copy(sees = true, pictures = true)).ways[1].to?.host)
        fun request(s: Settings.All) = lines(s).ways[0].to
        assertEquals(S.leaves_anthropic, request(own.copy(brain = ANTHROPIC))?.name)
        for (provider in AddressProvider.entries) {
            assertEquals(provider.title, request(own.copy(address = provider.address))?.host)
            assertEquals(provider.address, request(own.copy(address = provider.address))?.address)
        }
        for (wrong in listOf(own.copy(address = "https://example.com/?a=b"), own.copy(address = "https://mia@example.com"), own.copy(address = ""), own.copy(model = ""))) assertNull(lines(wrong).brain)
        assertTrue(S.leaves_recording_language in lines(own.copy(language = "en")).ways[2].details)
    }

    /** What a search can lead to on the page that a line opens, so that the setting is in view. */
    @Test fun linesLeadToTheirSetting() {
        for (settings in listOf(local, local.copy(brain = ANTHROPIC), local.copy(speaks = false, voiceAddress = away))) for (mic in bool)
            for (way in privacyLines(settings, true, mic, 36).ways) if (way.ring.isNotEmpty())
                assertEquals(way.ring, way.page, settingsIndex.single { it.id == way.ring }.page)
    }

    @Test fun addressesBreakAtPunctuationAndStayExact() {
        for (text in listOf("", "a", "https://example.com:8080/v1/chat-models", "http://[::1]/v1", "meta-llama/Llama-3.3-70B_Instruct", "...", "/")) {
            val shown = Punctuated.filter(androidx.compose.ui.text.AnnotatedString(text))
            assertEquals(text, shown.text.text.replace("\u200B", ""))
            val map = shown.offsetMapping
            for (i in 0..text.length) assertEquals(i, map.transformedToOriginal(map.originalToTransformed(i)))
            for (i in 0..shown.text.length) assertTrue(map.transformedToOriginal(i) in 0..text.length)
            assertEquals(shown.text.length, map.originalToTransformed(text.length))
            assertEquals("\u2066" + shown.text.text + "\u2069", addressLabel(text))
        }
        assertEquals("https://\u200Bexample.com:\u200B8080", Punctuated.filter(androidx.compose.ui.text.AnnotatedString("https://example.com:8080")).text.text)
        assertEquals("https://example.com", "https://\nexample.com\r\n".oneLine())
    }

    @Test fun displayHyphensDoNotChangeTheNote() {
        val note = "One\u00adtwoandthree"
        val shown = divided(androidx.compose.ui.text.AnnotatedString(note), listOf(7, 10), '\u00ad')
        assertEquals("One\u00adtwo\u00adand\u00adthree", shown.text.text)
        for (i in 0..note.length) with(shown.offsetMapping) { assertEquals(i, transformedToOriginal(originalToTransformed(i))) }
    }

    @Test fun aHostKeepsItsEnding() {
        assertEquals("\u2066speech.\u200Bexample.com\u2069", addressLabel("speech.example.com"))
        assertEquals("\u2066https://\u200Bexample.com\u2069", addressLabel("https://example.com"))
    }

    @Test fun picturesTakeTheSameRouteEvenWhileWaiting() {
        val settings = local.copy(brain = ADDRESS, model = "example", address = AddressProvider.OPENROUTER.address, sees = true, pictures = true)
        for (connected in bool) {
            val lines = privacyLines(settings, connected, true, 36)
            val pair = lines.groups.getValue(if (connected) S.leaves_now else S.leaves_after)
            assertEquals(listOf(S.leaves_via_router, S.leaves_picture_router), pair.map { it.trigger })
            assertEquals(pair.first().target, pair.last().target)
            assertEquals(setOf(S.leaves_local), privacyLines(settings, connected, true, 36, noKey = true).groups.keys)
        }
    }

    @Test fun repairsIncludeEveryDisabledKind() {
        val kinds = Notices.CHANNELS.map { it.second }
        for (mask in 0..7) {
            val disabled = kinds.filterIndexed { i, _ -> mask and (1 shl i) != 0 }.toSet()
            val rows = permissions(36, true, true, true, true, disabled = disabled)
            val repairs = repairsFor(rows, false, false, "")
            when (mask) {
                0 -> assertTrue(repairs.isEmpty())
                7 -> assertEquals(Route.Notifications, repairs.single().route)
                else -> assertEquals(disabled, repairs.map { it.channel }.toSet())
            }
        }
    }

    @Test fun optionalPermissions() {
        for (brightness in bool) for (quiet in bool) {
            val rows = permissions(36, true, true, true, true, brightness = brightness, quiet = quiet).filter { it.optional }
            assertEquals(2, rows.size)
            // Only Android can turn them off again, so the way there stays when they are on.
            assertEquals(Route.Brightness, rows.single { it.grant == Grant.Brightness }.route)
            assertEquals(Route.Quiet, rows.single { it.grant == Grant.Quiet }.route)
            for (row in rows) assertEquals(S.leaves_open_android, row.button)
            assertEquals(brightness, rows.single { it.grant == Grant.Brightness }.state == S.leaves_on)
            assertEquals(quiet, rows.single { it.grant == Grant.Quiet }.state == S.leaves_on)
        }
    }

    @Test fun `what is on leads to where Android can take it back`() {
        val on = permissions(36, true, true, true, true).filter { !it.optional }
        assertEquals(3, on.size)
        for (row in on) assertNull(row.route)
        assertEquals(mapOf(Grant.Access to Route.Accessibility, Grant.Mic to Route.App, Grant.Notices to Route.Notifications), on.associate { it.grant to it.back })
    }

    @Test fun `a sum runs from left to right and words run as they are written`() {
        for (text in listOf("84 ÷ 7", "84 - 7", "84-7", "12 × 3.5 = 42", "+49 30 1234", "7:30", "50 %")) {
            assertTrue(text, sum(text))
            assertEquals("\u2066$text\u2069", level(text))
        }
        for (text in listOf("", "÷", "84 plus 7", "Timer 3", "٨٤ ÷ ٧", "احسب 84 ÷ 7", "8ኛ")) {
            assertFalse(text, sum(text))
            assertEquals(text, level(text))
        }
    }

    @Test fun permissionActions() {
        for (api in listOf(30, 32, 33, 34, 36)) for (connected in bool) for (enabled in bool) for (mic in bool)
            for (notices in bool) for (fixed in bool) for (channel in listOf(0) + Notices.CHANNELS.map { it.second }) {
                val rows = permissions(api, connected, enabled, mic, notices, fixed, fixed, setOf(channel) - 0)
                assertTrue(rows.dropWhile { it.route != null }.all { it.route == null })
                val access = rows.single { it.grant == Grant.Access }
                assertEquals(if (connected) null else Route.Accessibility, access.route)
                assertEquals(!connected && enabled, access.state == S.leaves_unconnected)
                assertFalse(rows.any { it.showHelp(api, tried = false) })
                val help = rows.filter { it.showHelp(api, tried = true) }
                assertEquals(if (api >= 33 && !connected && !enabled) listOf(access) else emptyList(), help)
                assertEquals(when { mic -> null; fixed -> Route.App; else -> Route.AskMic }, rows.single { it.grant == Grant.Mic }.route)
                assertEquals(when {
                    notices && channel != 0 -> Route.Channel
                    notices -> null
                    api < 33 -> Route.Notifications
                    fixed -> Route.App
                    else -> Route.AskNotifications
                }, rows.single { it.grant == Grant.Notices }.route)
                assertEquals(if (notices) channel else 0, rows.single { it.grant == Grant.Notices }.channel)
                assertEquals(!notices || channel != 0, rows.single { it.grant == Grant.Notices }.state == S.leaves_off)
            }
    }

    private val day = 86_400_000L
    private val now = 100 * day
    private fun history(store: Store) = History(store) { now }
    private fun entry(age: Long) = History.Entry(now - age, "Tea", Status.DONE, "Done", emptyList())

    @Test fun previewNeverPrunesAndMatchesWhatIsDeleted() {
        for ((days, count) in listOf(0 to 5, 1 to 4, 7 to 2)) {
            val store = MemoryStore()
            val history = history(store)
            listOf(0L, day, day * 7 - 1, day * 7, day * 29).forEach { history.add(entry(it)) }
            val before = store.read("history")
            val plan = shortens(store, days, now)!!
            assertEquals(count, plan.count)
            assertEquals(30, history.days)
            assertEquals(before, store.read("history"))
            assertTrue(shorten(store, plan, now))
            assertEquals(5 - count, history.all.size)
            assertEquals(days, history.days)
        }
    }

    @Test fun staleCountsAndDamage() {
        val store = MemoryStore()
        val history = history(store)
        assertEquals(0, shortens(store, 0, now)?.count)
        history.add(entry(day - 1))
        val old = shortens(store, 1, now)!!
        assertFalse(shorten(store, old, now + 1))
        val off = shortens(store, 0, now)!!
        history.add(entry(0))
        assertFalse(shorten(store, off, now))
        assertEquals(2, history.all.size)
        assertEquals(30, history.days)
        store.write("settings", "broken")
        assertNull(shortens(store, 0, now))
        store.delete("settings")
        store.write("history", "broken")
        assertNull(shortens(store, 0, now))
        assertEquals("broken", store.read("history"))
    }

    @Test fun notesUndoKeepsOrderAndDoesNotOverwriteNewNotes() {
        val store = MemoryStore()
        val notes = Notes(store)
        listOf("Tea", "Parking", "Weekend").forEach(notes::add)
        val original = readNotes(store)
        val undo = forget(store, "Parking", "changed")
        assertEquals(listOf("Tea", "Weekend"), notes.all)
        undo()
        assertEquals(original, readNotes(store))
        val again = forget(store, "Tea", "changed")
        notes.add("Tomorrow")
        assertThrows(Trouble::class.java) { again() }
        assertThrows(Trouble::class.java) { forgetAll(store, original, "changed") }
        assertEquals(listOf("Parking", "Weekend", "Tomorrow"), notes.all)
        forgetAll(store, readNotes(store), "changed")
        assertEquals(SavedNotes.Ready(emptyList<String>()), readNotes(store))
        store.write("notes", "broken")
        assertEquals(SavedNotes.Damaged, readNotes(store))
        store.delete("notes")
        notes.add("New")
        assertThrows(Trouble::class.java) { forgetAll(store, SavedNotes.Damaged, "changed") }
        assertEquals(listOf("New"), notes.all)
    }
}
