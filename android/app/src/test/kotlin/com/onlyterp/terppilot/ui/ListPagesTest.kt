package com.onlyterp.terppilot.ui

import androidx.lifecycle.SavedStateHandle
import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.Closed.Shut
import terp.core.History.Entry
import terp.core.Routines.Routine

class ListPagesTest {
    @Test fun whatWasTypedStaysAsLongAsTheWayBackLeadsThroughIt() {
        val saved = SavedStateHandle()
        val rotation = Rotation(saved)
        val (list, first, second) = listOf(Place(Page.Routines), Place(Page.RoutineEdit, "Morning"), Place(Page.RoutineEdit, "Bedtime")).map { it.toString() }
        for (page in listOf(first, second)) { rotation.words[page] = mutableMapOf("routine" to (null to "words")); rotation.typed += page }
        rotation.keep(listOf(list, first, second))
        assertEquals(setOf(first, second), rotation.words.keys)
        // Android's own memory gets the names of the pages and not a word of what stands there.
        assertEquals("$first\n$second", saved.get<String>("typed"))
        assertEquals("both say so after Android ended the app", setOf(first, second), Rotation(SavedStateHandle(mapOf("typed" to saved.get<String>("typed")))).lost)
        rotation.keep(listOf(list, first))
        assertEquals(setOf(first), rotation.words.keys)
        assertEquals(first, saved.get<String>("typed"))
        rotation.keep(listOf(list))
        assertTrue(rotation.words.isEmpty() && rotation.typed.isEmpty() && saved.get<String>("typed") == null)
    }

    @Test fun aPageThatIsOpenedStartsAtItsTopAndOneThatIsComeBackToDoesNot() {
        val (home, settings, thinking, leaves, private) = listOf(Page.Home, Page.Settings, Page.Thinking, Page.Leaves, Page.Private).map { Place(it).toString() }
        val way = listOf(home, settings, leaves)
        assertEquals("nothing changed, as when the phone is turned", emptyList<String>(), opened(way, way))
        assertEquals(listOf(leaves), opened(listOf(home, settings), way))
        assertEquals(listOf(private), opened(way, way + private))
        assertEquals("back out of a page below it", emptyList<String>(), opened(way + private, way))
        assertEquals("the list of Settings stays where it was", emptyList<String>(), opened(way, listOf(home, settings)))
        assertEquals("opened once more, from the list beside it", listOf(leaves), opened(way + thinking, listOf(home, settings, thinking, leaves)))
        assertEquals("a search leads through a page", listOf(thinking, private), opened(listOf(home, settings), listOf(home, settings, thinking, private)))
        assertEquals("the places in the bar", emptyList<String>(), opened(way, listOf(home, Place(Page.History).toString())))
    }

    @Test fun todayEndsAtMidnightWhereThePhoneIs() {
        val minute = 60_000L
        for ((now, zone, left) in listOf(
            Triple("2026-12-28T10:00:00Z", "UTC", 14 * 60 * minute),
            Triple("2026-12-28T13:59:00Z", "Australia/Sydney", (23 * 60 + 1) * minute),
            Triple("2026-03-28T23:30:00Z", "Europe/Berlin", (22 * 60 + 30) * minute),
        )) assertEquals(zone, left, untilMidnight(Instant.parse(now), ZoneId.of(zone)))
    }

    @Test fun pastedWebsiteKeepsOnlyTheHost() {
        for (text in listOf("example.com", "//www.EXAMPLE.com./page", "https://Mia@example.com:443/notes?draft=hello#private", "example.com/a?b=c"))
            assertEquals(Shut("example.com"), website(text))
        assertEquals(Shut("192.168.1.20"), website("192.168.1.20:8000"))
        assertEquals(Shut("xn--bcher-kva.example"), website("https://bücher.example"))
        for (text in listOf("", "Calculator", "Notes and Calendar", "https://", "file:///folder", "https://example.com\\@evil.example", "my bank.com", "example.com:wrong", "example.com:70000"))
            assertNull(website(text))
    }

    @Test fun filtersOverlapAndSearchIncludesResultsAndSteps() {
        val entries = Status.entries.map { Entry(1, "Schedule", it, "Nothing was sent.", listOf("Opened Messages")) }
        fun found(filter: Filter) = entries.filter { it.matches(filter, "") }.map { it.status }.toSet()
        assertEquals(Status.entries.toSet(), found(Filter.ALL))
        assertEquals(setOf(Status.DONE, Status.ANSWER), found(Filter.DONE))
        assertEquals(setOf(Status.ASK, Status.DECLINED), found(Filter.ASKED))
        assertEquals(setOf(Status.DECLINED, Status.STOPPED, Status.UNPROVEN, Status.FAIL, Status.ERROR), found(Filter.NOT_DONE))
        for (query in listOf("SCHEDULE", "sent", "messages")) assertTrue(entries.first().matches(Filter.ALL, query))
        assertFalse(entries.first().matches(Filter.DONE, "Clock"))
    }

    @Test fun anAppInTwoProfilesIsOneChoice() {
        fun app(name: String, pack: String, work: Boolean) = App(Shut(name, pack), work) { error("no icon") }
        val apps = listOf(app("Notes", "com.example.notes", true), app("Calendar", "com.example.calendar", true), app("Notes", "com.example.notes", false))
        val found = choices(apps, emptyList(), "")
        assertEquals(listOf("com.example.calendar", "com.example.notes"), found.map { it.item.pack })
        assertFalse(found.last().work)
        assertEquals(1, choices(apps, emptyList(), " NOTES ").size)
        assertEquals(listOf("Calendar"), choices(apps, listOf(Shut("Notes", "com.example.notes")), "").map { it.item.name })
    }

    @Test fun anAppWithAnotherNameAtWorkIsFoundByBoth() {
        val apps = listOf(App(Shut("Alpha", "com.example.pack"), true) { error("no icon") }, App(Shut("Zulu", "com.example.pack"), false) { error("no icon") })
        assertEquals(listOf("Zulu"), apps.once().map { it.item.name })
        for (query in listOf("", "alpha", "zulu", "example")) assertEquals(query, listOf("Zulu"), choices(apps, emptyList(), query).map { it.item.name })
        assertTrue(choices(apps, listOf(Shut("Alpha", "com.example.pack")), "").isEmpty())
    }

    @Test fun theFirstMistakeOfARoutineIsFound() {
        val good = listOf("Check my battery")
        assertNull(mistake("Morning", good))
        assertEquals(Mistake(null, null), mistake(" ", listOf("")))
        for (name in listOf("Yes", "Stop now", "Para todo", "Стоп")) assertEquals(name, Mistake(null, Line.Key.ROUTINE_NAME_TAKEN), mistake(name, listOf("")))
        assertNull("an older one keeps its name", mistake("Mai", good, "Mai"))
        assertEquals(Mistake(null, Line.Key.ROUTINE_NAME_TAKEN), mistake("Mai", good, "Morning"))
        assertEquals("one sentence would start two", Mistake(null, Line.Key.ROUTINE_NAME_TAKEN), mistake("Run Mai", good, others = listOf("Mai")))
        assertNull("it keeps its name", mistake("Run Mai", good, "Run Mai", listOf("Mai", "Run Mai")))
        assertEquals(Mistake(null, Line.Key.NO_KEEP_SECRETS), mistake("My PIN", good))
        assertEquals(Mistake(1, null), mistake("Morning", good + " " + ""))
        assertEquals(Mistake(1, Line.Key.NO_KEEP_SECRETS), mistake("Morning", good + "Type my password" + ""))
        // Whatever the core refuses, the page has to point at.
        for ((name, steps) in listOf("Morning" to good, "" to good, "no" to good, "Stop now" to good, "My PIN" to good, "Morning" to listOf("Say otp"), "Morning" to listOf(" "))) {
            val refused = runCatching { Routines(MemoryStore()).save(Routine(name, steps)) }.isFailure
            assertEquals(name, refused, mistake(name, steps) != null)
        }
    }

    @Test fun onlyABrokenHistoryCanBeDeleted() {
        val entry = Entry(System.currentTimeMillis() - 1000, "Tea", Status.DONE, "Done", emptyList())
        val store = MemoryStore()
        assertFalse(historyLost(store))
        History(store).add(entry)
        val saved = store.read("history")
        assertFalse(deleteLost(store))
        assertEquals(saved, store.read("history"))
        // Nobody can write: the history itself is fine.
        assertFalse(historyLost(object : Store by store { override fun write(name: String, text: String) { throw Trouble("full") } }))
        store.write("settings", "broken")
        assertFalse(deleteLost(store))
        assertEquals(saved, store.read("history"))
        store.delete("settings")
        store.write("history", "broken")
        assertTrue(historyLost(store))
        assertEquals("broken", store.read("history"))
        store.write("routines", "[]")
        assertTrue(deleteLost(store))
        assertNull(store.read("history"))
        assertEquals("[]", store.read("routines"))
        assertEquals(emptyList<Entry>(), History(store).read())
        assertTrue(historyLost(object : Store by store { override fun read(name: String) = if (name == "history") throw Trouble("no") else store.read(name) }))
        // There is a way on, too, when the settings can't be read either. They have no say in it.
        assertTrue(historyLost(object : Store by store { override fun read(name: String) = if (name == "history" || name == "settings") throw Trouble("no") else store.read(name) }))
    }
}
