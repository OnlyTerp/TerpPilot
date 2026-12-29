package com.onlyterp.terppilot.widgets

import com.onlyterp.terppilot.R.string as S
import org.junit.Assert.*
import org.junit.Test
import terp.core.Look
import terp.core.Routines.Routine
import terp.core.View
import terp.core.View.Mode

class WidgetsTest {
    @Test fun tileNamesTheActualAction() {
        val type = talkLeads(true, false, true)
        assertEquals(S.widgets_type, subtitle(true, Mode.IDLE, type))
        assertEquals(S.widgets_connect, subtitle(true, Mode.DONE, talkLeads(false, false, true)))
        assertEquals(S.widgets_talk, subtitle(true, Mode.IDLE, talkLeads(true, true, true)))
        assertEquals(S.widgets_waiting, subtitle(true, Mode.ASKING, type))
        assertEquals(S.widgets_setup, subtitle(false, Mode.IDLE, type))
    }

    @Test fun neverTrustMissingOrMixedHosts() {
        assertFalse(Look.All().answers)
        assertFalse(Look.All().names)
        for (sdk in 30..35) assertFalse(homeOnly(sdk, true, 1, 9))
        assertFalse(homeOnly(36, false, 1, 9))
        for (host in listOf(0, 2, 3, 4, 8, 9)) assertFalse(homeOnly(36, true, host, 9))
        for (provider in listOf(0, 1, 2, 3, 8, 11)) assertFalse(homeOnly(36, true, 1, provider))
        assertTrue(homeOnly(36, true, 1, 9))
    }

    @Test fun tileNeverAnswersOrActsOnAReplacedTask() {
        for (mode in Mode.entries) {
            val view = View(mode)
            assertEquals(TileTap.Ignore, tileTap(view, view, false, true))
            assertEquals(TileTap.Ignore, tileTap(view, view.copy(), true, true))
            assertEquals(TileTap.Open, tileTap(view, view, true, false))
            val question = view.copy(question = "Continue?")
            assertEquals(TileTap.Open, tileTap(question, question, true, true))
            val expected = when (mode) {
                Mode.IDLE, Mode.DONE -> TileTap.Talk
                Mode.LISTENING, Mode.WORKING -> TileTap.Stop
                Mode.ASKING -> TileTap.Open
            }
            assertEquals(expected, tileTap(view, view, true, true))
        }
    }

    @Test fun tileSubtitleReflectsConnectAndType() {
        assertEquals(S.widgets_setup, subtitle(false, Mode.IDLE, Destination.Talk))
        assertEquals(S.widgets_talk, subtitle(true, Mode.IDLE, Destination.Talk))
        assertEquals(S.widgets_connect, subtitle(true, Mode.IDLE, Destination.Connect))
        assertEquals(S.widgets_type, subtitle(true, Mode.IDLE, Destination.Type))
        assertEquals(S.home_talk_setup, subtitle(true, Mode.IDLE, Destination.Speech))
        assertEquals(S.widgets_working, subtitle(true, Mode.WORKING, Destination.Connect))
        assertEquals(S.widgets_waiting, subtitle(true, Mode.ASKING, Destination.Type))
    }

    @Test fun wholeRoutinesKeepTheirOrderAndLeaveSpaceForAll() {
        val names = listOf("Morning", "Evening", "Focus", "Walk")
        fun rows(width: Int, height: Int, bare: Boolean = false, values: List<String> = names) =
            routineRows(values, height - 24, width - 24, bare, { it }) { name, space, _ ->
                if (name.length * 10 <= space) 48 else null
            }.rows
        assertTrue(rows(176, 100).isEmpty())
        assertEquals(listOf(listOf("Morning")), rows(176, 152))
        assertEquals(listOf(listOf("Morning"), listOf("Evening")), rows(176, 176))
        assertEquals(names.chunked(2), rows(369, 372))
        assertEquals(names.chunked(1), rows(369, 372, bare = true))
        // Without sign and arrow a name has 52 dp more, and still nothing is skipped.
        val wider = listOf("Early morning", "Evening", "One that is far too long")
        assertTrue(rows(176, 176, values = wider).isEmpty())
        assertEquals(wider.take(2).chunked(1), rows(176, 372, bare = true, values = wider))
        val longer = listOf("Morning", "An unusually long name", "Evening")
        assertEquals(longer.chunked(1), rows(369, 372, values = longer))
        assertEquals(listOf(listOf("Morning")), rows(176, 372, values = longer))
    }

    @Test fun twoColumnRoutinesAccountForSixteenDpGap() {
        val items = listOf("Morning", "Evening")
        // wide = 240 -> col2Space = (240 - 16)/2 - 56 = 56 dp. At 10 dp/char "Morning" needs 70 dp -> 1 col.
        val narrow = routineRows(items, 200, 240, false, { it }) { name, space, _ -> if (name.length * 10 <= space) 48 else null }
        assertEquals(listOf(listOf("Morning"), listOf("Evening")), narrow.rows)
        // wide = 268 -> col2Space = (268 - 16)/2 - 56 = 70 dp -> 2 cols.
        val wide = routineRows(items, 200, 268, false, { it }) { name, space, _ -> if (name.length * 10 <= space) 48 else null }
        assertEquals(listOf(listOf("Morning", "Evening")), wide.rows)
    }

    @Test fun routineBindingSurvivesMoveAndRejectsRenameDeleteOrStepEdit() {
        val salt = "test-salt-123"
        val morning = Routine("Morning", listOf("Check battery", "Tell weather"))
        val bedtime = Routine("Bedtime", listOf("Turn on Do Not Disturb"))
        val walk = Routine("Walk", listOf("Start timer"))
        val initial = listOf(morning, bedtime, walk)
        val morningKey = routineKey(morning, salt)
        val bedtimeKey = routineKey(bedtime, salt)

        // Key must never leak routine name or steps into the launcher intent.
        assertFalse(morningKey.contains("Morning", ignoreCase = true))
        assertFalse(morningKey.contains("battery", ignoreCase = true))
        assertEquals(32, morningKey.length)
        assertNotEquals(morningKey, bedtimeKey)
        assertEquals("Morning", findRoutine(morningKey, initial, salt))

        // Move: Morning shifts from index 0 to index 2; tap still opens Morning, not Bedtime.
        val moved = listOf(bedtime, walk, morning)
        assertEquals("Morning", findRoutine(morningKey, moved, salt))
        assertEquals("Bedtime", findRoutine(bedtimeKey, moved, salt))

        // Delete: Morning removed; tap does not open Bedtime (which is now index 0).
        val deleted = listOf(bedtime, walk)
        assertNull(findRoutine(morningKey, deleted, salt))
        assertEquals("Bedtime", findRoutine(bedtimeKey, deleted, salt))

        // Rename: Morning renamed to Early; stale Morning tap does not silently open Early.
        val renamed = listOf(morning.copy(name = "Early"), bedtime, walk)
        assertNull(findRoutine(morningKey, renamed, salt))

        // Step change: same name with changed steps also invalidates the stale widget key.
        val edited = listOf(morning.copy(goals = listOf("Check battery")), bedtime, walk)
        assertNull(findRoutine(morningKey, edited, salt))

        // Empty or bogus key never matches.
        assertNull(findRoutine(null, initial, salt))
        assertNull(findRoutine("", initial, salt))
        assertNull(findRoutine("0", initial, salt))
    }

    @Test fun talkRechecksAccessAndMicrophone() {
        assertEquals(Destination.Connect, talkLeads(false, true, true))
        assertEquals(Destination.Type, talkLeads(true, false, true))
        assertEquals(Destination.Talk, talkLeads(true, true, true))
        assertEquals("a microphone alone hears nothing", Destination.Speech, talkLeads(true, true, false))
        assertEquals("whoever types misses no speech", Destination.Type, talkLeads(true, false, false))
        assertEquals("the connection comes first", Destination.Connect, talkLeads(false, true, false))
        assertFalse(Widgets.mayStop(null, View(Mode.WORKING)))
        assertFalse(Widgets.mayStop("old", View(Mode.ASKING, question = "Continue?")))
    }

    @Test fun privateAnswerCannotReturnAfterScreenOffOrExpiry() {
        assertTrue(freshAnswer(10, 10, 9))
        assertFalse(freshAnswer(10, 11, 10))
        assertFalse(freshAnswer(10, 30, 20))
        assertFalse(freshAnswer(10, 9, 0))
        assertTrue(freshAnswer(10, 180009, 0))
        assertFalse(freshAnswer(10, 180010, 0))
    }

    @Test fun hiddenForAWhileIsNotOff() {
        assertEquals(2000L, hiddenUntil(Look.All(away = 2000), 1999))
        assertNull(hiddenUntil(Look.All(away = 2000), 2000))
        assertNull(hiddenUntil(Look.All(), 1999))
        assertNull(hiddenUntil(Look.All(showBubble = false, away = 2000), 1999))
    }

    @Test fun oneStopFollowsTheRunAcrossStepsAndQuestions() {
        val first = View(Mode.WORKING, "Check battery", run = 7)
        val key = Widgets.task(first)
        assertNotNull(key)
        val second = first.copy(heard = "Start a timer")
        assertTrue(Widgets.mayStop(key, second))
        assertEquals(key, Widgets.task(second))
        val question = second.copy(mode = Mode.ASKING, question = "Continue?")
        assertNull(Widgets.task(question))
        assertFalse(Widgets.mayStop(key, question))
        assertFalse(Widgets.mayStop(key, second.copy(question = "Continue?")))
        assertEquals(key, Widgets.task(second))
        assertFalse(Widgets.mayStop(key, second.copy(mode = Mode.DONE)))
        val next = second.copy(run = 8)
        assertFalse(Widgets.mayStop(key, next))
        assertNotEquals(key, Widgets.task(next))
        assertFalse(Widgets.mayStop(key, next))
    }

    @Test fun staleStopIsNotANewRequest() {
        val working = View(Mode.WORKING)
        assertEquals(TileTap.Finished, tileTap(working, View(Mode.DONE), true, true))
        assertEquals(TileTap.Finished, tileTap(working, View(), true, true))
        assertEquals(TileTap.Ignore, tileTap(working, View(Mode.WORKING), true, true))
        assertEquals(TileTap.Ignore, tileTap(working, View(Mode.ASKING), true, true))
    }

    @Test fun setupAndMenuOrder() {
        assertEquals(listOf(Destination.Home), menu(true).map { it.action })
        assertEquals("Talk would connect it first", listOf(Destination.Connect, Destination.Type, Destination.All, Destination.Settings), menu(false, Destination.Connect).map { it.action })
        assertEquals("Talk would open the keyboard", listOf(Destination.Type, Destination.All, Destination.Settings), menu(false, Destination.Type).map { it.action })
        assertEquals("Talk would hear nothing", listOf(S.home_talk_setup, S.widgets_type, S.widgets_routines, S.settings), menu(false, Destination.Speech).map { it.name })
        assertEquals(listOf(Destination.Talk, Destination.Type, Destination.All, Destination.Settings), menu(false).map { it.action })
        assertEquals(listOf("Ask", "Status", "Talk", "Routines"), Widget.entries.map { it.name })
        assertEquals(listOf(Widget.Status, Widget.Routines), Widget.entries.filter { it.privacy })
    }
}
