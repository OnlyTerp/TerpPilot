package com.onlyterp.terppilot.draw

import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.ApplicationInfo
import android.content.pm.ResolveInfo
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.*
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.*
import com.onlyterp.terppilot.ui.Pages
import org.robolectric.Shadows.shadowOf
import terp.core.*

private fun Terp.examples() {
    routines.save(Routines.Routine("Morning check", listOf("Check my battery", "Tell me the weather", "Read my first appointment")))
    routines.save(Routines.Routine("Bedtime", listOf("Turn on Do Not Disturb", "Set an alarm for 7:00")))
}

@Suppress("DEPRECATION")
private fun Terp.launchers() {
    val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
    val labels = listOf("Calculator", "Calendar", "Camera", "Clock", "Files", "Notes", "Notes", "My bank", "Health")
    shadowOf(packageManager).setResolveInfosForIntent(intent, labels.mapIndexed { i, label ->
        ResolveInfo().apply {
            nonLocalizedLabel = label
            activityInfo = ActivityInfo().apply {
                packageName = "com.example.app$i"
                name = "Main"
                nonLocalizedLabel = label
                exported = true
                applicationInfo = ApplicationInfo().apply { packageName = "com.example.app$i" }
            }
        }
    })
}

private val timerAt = System.currentTimeMillis() - 60_000
private fun Terp.requests() {
    history.add(History.Entry(timerAt, "Set a timer for ten minutes", Status.DONE, "Timer started.", listOf("Opened Clock", "Started a ten-minute timer")))
    history.add(History.Entry(timerAt - 60_000, "Send Priya the schedule", Status.DECLINED, "It wasn’t sent.", emptyList()))
    history.add(History.Entry(timerAt - 86_400_000, "Open my calendar", Status.UNPROVEN, "Check your calendar.", emptyList()))
}

private val inTwoProfiles = listOf("Calculator" to false, "Calendar" to false, "Calendar" to true, "Notes" to false, "Team chat" to true).map { (name, work) ->
    App(Closed.Shut(name, "com.example." + name.lowercase().replace(" ", "")), work) { error("no icon") }
}

/** One app that has another name at work. */
private val twoNames = listOf(App(Closed.Shut("Alpha", "com.example.pack"), true) { error("no icon") }, App(Closed.Shut("Zulu", "com.example.pack"), false) { error("no icon") })

@Composable private fun Listed(page: Page, draw: @Composable (Pages) -> Unit) {
    val app = Terp.here
    val scope = rememberCoroutineScope()
    val ui = remember { Pages(app, mutableStateOf(listOf(Place(page).toString())), scope).apply { microphone = Microphone.allowed(app); notices = true } }
    Dressed(app.look.all) { CompositionLocalProvider(LocalContentColor provides tones.ink) { PagesView(ui) {
        when (it.page) {
            page -> draw(ui)
            Page.Routines -> RoutinesPage(ui)
            Page.History -> HistoryPage(ui)
            else -> SettingsPage(ui)
        }
    } } }
}

internal val listsScenes = listOf(
    Scene("ListsPrivate", Page.Private, fill = { launchers(); closed.add(Closed.Shut("My bank", "com.example.app7")); closed.add(Closed.Shut("Health", "com.example.app8")) }),
    Scene("ListsSites", Page.Private, fill = { closed.add(Closed.Shut("example.com")) }),
    Scene("ListsPrivateEmpty", Page.Private),
    Scene("ListsAdd", Page.AddPrivate, fill = { launchers() }),
    Scene("ListsDamaged", Page.Private, fill = { store.write("closed", "broken") }),
    Scene("ListsReplace", Page.NewPrivate, fill = { store.write("closed", "broken"); launchers() }),
    Scene("ListsReplaceFilled", Page.NewPrivate, fill = { store.write("closed", "broken"); launchers() }, alone = { Listed(Page.NewPrivate) {
        // The page before this one has already kept its empty list there.
        val rotation = rotation()
        remember { rotation.words.remove(Place(Page.NewPrivate).toString()); true }
        NewPrivatePage(it, listOf(Closed.Shut("My bank", "com.example.app7"), Closed.Shut("Health", "com.example.app8")))
    } }),
    Scene("ListsRoutines", Page.Routines, fill = { examples() }),
    Scene("ListsWaiting", Page.Routines, fill = { examples() }, alone = { Listed(Page.Routines) { ui ->
        val rotation = rotation()
        // As if somebody had begun with an example and saved another routine first.
        remember {
            val page = Place(Page.RoutineEdit, "!!").toString()
            rotation.words[page] = mutableMapOf("routine" to (null to RoutineDraft(null, Routines.Routine("Late evening", listOf("Set an alarm for 7:00"))).also { it.label = "Evening" }))
        }
        RoutinesPage(ui)
    } }),
    Scene("ListsRoutine", Page.Routine, what = "Morning check", fill = { examples() }),
    Scene("ListsLeft", Page.RoutineEdit, alone = { Listed(Page.RoutineEdit) { ui ->
        val draft = drafted(ui, "routine") { RoutineDraft(null, Routines.Routine("", listOf(""))) }
        LaunchedEffect(draft) { draft.label = "Leaving home"; draft.steps[0].value = "Turn the lights off"; draft.left = true }
        RoutineEditPage(ui, "")
    } }),
    Scene("ListsEdit", Page.RoutineEdit, what = "Morning check", fill = { examples() }),
    Scene("ListsNew", Page.RoutineEdit),
    Scene("ListsLong", Page.RoutineEdit, what = "Morning check", fill = { routines.save(Routines.Routine("Morning check", List(8) { "Check my battery and tell me how long it lasts" })) }),
    Scene("ListsSample", Page.RoutineEdit, what = "!"),
    Scene("ListsTaken", Page.RoutineEdit, what = "!", fill = { routines.save(Routines.Routine(spoken().getString(S.lists_morning), listOf("Check my battery"))) }),
    Scene("ListsEmpty", Page.Routines),
    Scene("ListsBroken", Page.Routines, fill = { store.write("routines", "broken") }),
    Scene("ListsRemove", Page.RoutineEdit, what = "!!!", fill = { store.write("routines", "broken") }),
    Scene("ListsHistory", Page.History, fill = { requests() }),
    Scene("ListsHistoryEmpty", Page.History),
    Scene("ListsHistoryOff", Page.History, settings = Settings.All(welcomed = true, historyDays = 0)),
    Scene("ListsHistoryBroken", Page.History, fill = { store.write("history", "broken") }),
    Scene("ListsHistoryStill", Page.History, fill = { store.write("history", "broken") }, alone = { Listed(Page.History) { ui -> Sheet(ui, ui.app.getString(com.onlyterp.terppilot.R.string.lists_history)) { HistoryTrouble(ui, true, {}) {} } } }),
    Scene("ListsProfiles", Page.AddPrivate, alone = { Listed(Page.AddPrivate) { AddPrivate(it, emptyList(), inTwoProfiles) } }),
    Scene("ListsTwoNames", Page.AddPrivate, alone = { Listed(Page.AddPrivate) { AddPrivate(it, emptyList(), twoNames) } }),
    Scene("ListsStartAgain", Page.AddPrivate, alone = { Listed(Page.AddPrivate) { ui ->
        LaunchedEffect(Unit) { ui.lost = ui.place.toString() }
        AddPrivate(ui, emptyList(), emptyList())
    } }),
    Scene("ListsRequest", Page.Request, what = timerAt.toString(), fill = { requests() }),
    Scene("ListsOutcomes", Page.History, fill = {
        Status.entries.forEachIndexed { i, status -> history.add(History.Entry(timerAt - i, "Open my calendar", status, "", emptyList())) }
    }),
    Scene("ListsNoBrain", Page.Request, what = timerAt.toString(), fill = {
        history.add(History.Entry(timerAt, "Read my first appointment", Status.FAIL, says(Line(Line.Key.CHOOSE_BRAIN)), emptyList()))
    }),
)
