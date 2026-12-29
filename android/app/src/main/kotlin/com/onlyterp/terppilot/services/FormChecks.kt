package com.onlyterp.terppilot.services

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import terp.core.Row
import terp.core.Step
import terp.core.Line
import terp.core.Trouble
import terp.core.Words

internal fun openFailure(what: String) = when (what) {
    "a music app" -> Line(PhoneText.OPEN_MUSIC)
    "the camera" -> Line(PhoneText.OPEN_CAMERA)
    "an email app" -> Line(PhoneText.OPEN_EMAIL)
    "the dialler" -> Line(PhoneText.OPEN_DIALLER)
    "the timers in Clock" -> Line(PhoneText.OPEN_TIMERS)
    else -> Line(PhoneText.OPEN_FAILED, what)
}

private fun defaultApp(what: String) = when (what) {
    "a music app" -> Line(PhoneText.DEFAULT_MUSIC)
    "the camera" -> Line(PhoneText.DEFAULT_CAMERA)
    "an email app" -> Line(PhoneText.DEFAULT_EMAIL)
    "the dialler" -> Line(PhoneText.DEFAULT_DIALLER)
    "the timers in Clock" -> Line(PhoneText.DEFAULT_TIMERS)
    else -> Line(PhoneText.DEFAULT_APP, what)
}

internal fun Context.formHandler(intent: Intent, what: String): ComponentName {
    val target = intent.resolveActivity(packageManager) ?: throw Trouble(openFailure(what))
    val flags = if (intent.component == null) PackageManager.MATCH_DEFAULT_ONLY else 0
    val candidates = packageManager.queryIntentActivities(intent, flags)
        .map { it.activityInfo.packageName to it.activityInfo.name }
    if (!isHandler(target.packageName, target.className, candidates))
        throw Trouble(defaultApp(what))
    return target
}

// A system chooser can resolve the intent without being one of its handlers.
internal fun isHandler(pack: String, activity: String, candidates: List<Pair<String, String>>): Boolean =
    pack != "android" && (pack to activity) in candidates

private val schedule = Regex(
    """(?:(?:next|this) )?(?:(?:mon|tues|wednes|thurs|fri|satur|sun|week)days?|weekends?)|daily|weekly""",
    RegexOption.IGNORE_CASE
)

/** A brain that puts the days into the name would set an alarm that rings once. */
private val repeats = Regex("""\b(?:week ?days?|weekends?|daily|weekly|every|each)\b""", RegexOption.IGNORE_CASE)

internal fun clockLabel(step: Step): String {
    val label = step.string("for").orEmpty().let { if (Words.onlyTiming(it)) "" else it }
    val allowed = when {
        step.act == "alarm" -> setOf("do", "time", "days", "for", "say")
        "cancel" in step.raw -> setOf("do", "cancel", "say")
        else -> setOf("do", "seconds", "minutes", "for", "say")
    }
    val days = if (step.act == "alarm") step.days else null
    val once = days?.isEmpty() == true && (schedule.matches(label.trim()) || repeats.containsMatchIn(label))
    if (step.raw.keys.any { it !in allowed } || step.act == "alarm" && days == null || once)
        throw Trouble(Line(PhoneText.CLOCK_OPTIONS))
    return label
}

// The time may be a localized picker. Only check the text we can compare exactly.
internal fun showsEvent(rows: List<Row>, step: Step): Boolean {
    val fields = rows.filter { it.enabled && it.kind.holdsText && !it.secret && !it.web }
    val title = step.field("title")
    val event = fields.firstOrNull { it.value == title } ?: return false
    val place = step.string("place")?.takeIf { it.isNotBlank() } ?: return true
    return fields.any { it.id != event.id && it.value == place }
}
