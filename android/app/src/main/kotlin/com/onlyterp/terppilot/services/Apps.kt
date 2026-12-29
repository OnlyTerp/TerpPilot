package com.onlyterp.terppilot.services

import android.app.SearchManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.AlarmClock
import android.provider.ContactsContract
import android.provider.MediaStore
import terp.core.Closed
import terp.core.ReflexApps
import terp.core.Step
import terp.core.Line
import terp.core.Trouble
import terp.core.Unsure
import terp.core.containsSecret
import java.net.URLDecoder

private const val SPOTIFY = "com.spotify.music"
private const val MAPS = "com.google.android.apps.maps"

private suspend fun Context.named(intent: Intent, pack: String, name: String, closed: Closed) {
    if (packageManager.getLaunchIntentForPackage(pack) == null)
        throw Trouble(Line(PhoneText.APP_MISSING, name))
    open(intent.setPackage(pack), name, closed)
}

private suspend fun Context.search(url: String, closed: Closed): Line {
    val name = ReflexApps.searchApp(url) ?: throw Trouble(Line(PhoneText.SEARCH_UNKNOWN))
    val query = URLDecoder.decode(if (name == "Spotify") url.substringAfterLast('/') else url.substringAfterLast('='), "UTF-8")
    if (query.isBlank() || containsSecret(query)) throw Trouble(Line(PhoneText.DIFFERENT_SEARCH))
    when (name) {
        "YouTube" -> {
            val pack = "com.google.android.youtube"
            val intent = Intent(Intent.ACTION_SEARCH).setPackage(pack).putExtra(SearchManager.QUERY, query)
            named(if (intent.resolveActivity(packageManager) != null) intent else Intent(Intent.ACTION_VIEW, Uri.parse(url)), pack, name, closed)
        }
        "Play Store" -> named(Intent(Intent.ACTION_VIEW, Uri.parse("market://search?c=apps&q=" + Uri.encode(query))), "com.android.vending", name, closed)
        "Maps" -> named(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(query))), MAPS, name, closed)
        "Spotify" -> named(Intent(Intent.ACTION_VIEW, Uri.parse(url)), SPOTIFY, name, closed)
        else -> throw Trouble(Line(PhoneText.APP_UNKNOWN))
    }
    return Line(PhoneText.SEARCH_OPEN, name)
}

/** The checked foreground package can disambiguate a bare title for this request only. */
internal fun musicPlayer(player: String?, foreground: String?): String? {
    if (player != "") return player
    return when (foreground) {
        SPOTIFY -> "spotify"
        "com.google.android.apps.youtube.music" -> "youtube music"
        "com.apple.android.music" -> "apple music"
        else -> ""
    }
}

private suspend fun Context.play(step: Step, closed: Closed, foreground: String?): Nothing {
    val intent = Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH)
        .putExtra(MediaStore.EXTRA_MEDIA_FOCUS, "vnd.android.cursor.item/*")
        .putExtra(SearchManager.QUERY, step.field("query"))
    when (musicPlayer(step.string("player"), foreground)) {
        "", "the music app" -> open(intent, "a music app", closed)
        "spotify" -> named(intent, SPOTIFY, "Spotify", closed)
        "youtube music" -> named(intent, "com.google.android.apps.youtube.music", "YouTube Music", closed)
        "apple music" -> named(intent, "com.apple.android.music", "Apple Music", closed)
        else -> throw Trouble(Line(Line.Key.UNKNOWN_MUSIC_APP))
    }
    // An activity can open on sign-in or an empty library. Do not announce playback.
    throw Unsure(Line(PhoneText.MUSIC_UNSURE))
}

internal suspend fun Context.openApp(step: Step, closed: Closed, foreground: String?): Line {
    if (step.act == "go") return search(step.field("url"), closed)
    return when (step.field("kind")) {
        "play" -> play(step, closed, foreground)
        "photo", "video" -> {
            val video = step.string("kind") == "video"
            open(Intent(if (video) MediaStore.INTENT_ACTION_VIDEO_CAMERA else MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA), "the camera", closed)
            Line(PhoneText.CAMERA_OPEN)
        }
        "email" -> {
            val to = step.field("to")
            val subject = step.field("subject")
            val text = step.field("text")
            val uri = Uri.parse("mailto:" + Uri.encode(to, "@") + "?subject=" + Uri.encode(subject) + "&body=" + Uri.encode(text))
            open(Intent(Intent.ACTION_SENDTO, uri)
                .putExtra(Intent.EXTRA_EMAIL, arrayOf(to))
                .putExtra(Intent.EXTRA_SUBJECT, subject)
                .putExtra(Intent.EXTRA_TEXT, text), "an email app", closed)
            Line(PhoneText.EMAIL_OPEN)
        }
        "contact" -> {
            val form = Intent(Intent.ACTION_INSERT).setType(ContactsContract.Contacts.CONTENT_TYPE)
            step.string("name")?.let { form.putExtra(ContactsContract.Intents.Insert.NAME, it) }
            step.string("number")?.takeIf { it.isNotBlank() }?.let { form.putExtra(ContactsContract.Intents.Insert.PHONE, it) }
            open(form, "Contacts", closed)
            Line(PhoneText.CONTACTS_OPEN)
        }
        "alarms", "timers" -> {
            val alarms = step.string("kind") == "alarms"
            open(Intent(if (alarms) AlarmClock.ACTION_SHOW_ALARMS else AlarmClock.ACTION_SHOW_TIMERS), "Clock", closed)
            Line(PhoneText.CLOCK_OPEN)
        }
        "stopwatch" -> {
            // Android has no standard stopwatch intent. Open the user's Clock without starting anything.
            val pack = formHandler(Intent(AlarmClock.ACTION_SHOW_ALARMS), "Clock").packageName
            val clock = packageManager.getLaunchIntentForPackage(pack) ?: throw Trouble(Line(PhoneText.OPEN_CLOCK_FAILED))
            open(clock, "Clock", closed)
            Line(PhoneText.STOPWATCH_OPEN)
        }
        else -> throw Trouble(Line(PhoneText.UNKNOWN_APP_COMMAND))
    }
}
