package com.onlyterp.terppilot.ui

import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.widgets.Widget
import java.text.Normalizer

internal data class Setting(val id: String, val page: Page, @StringRes val name: Int, @StringRes val words: Int, @DrawableRes val sign: Int)

internal data class SearchReturn(val query: String, val position: Int, val id: String)

internal val Setting.privacyWidget: Widget? get() = when (id) {
    "widgets.answers" -> Widget.Status
    "widgets.names" -> Widget.Routines
    else -> null
}

// Even a result in another tab (History or Routines) goes back to the search.
internal fun resultPath(item: Setting, widgetIds: List<Int> = emptyList()): List<String> {
    val target = when {
        item.privacyWidget != null && widgetIds.isNotEmpty() ->
            Place(Page.WidgetPrivacy, "${item.privacyWidget!!.name}/${widgetIds.singleOrNull() ?: "pick"}")
        item.id == "language.speech" -> Place(item.page, "speak")
        else -> Place(item.page)
    }
    return listOf(Place(Page.Home), Place(Page.Settings), target).map { it.toString() }
}

// The first thirteen entries are also the four groups on Settings. No stored requests, app names or keys belong here.
internal val settingsIndex = listOf(
    Setting("thinking.now", Page.Thinking, S.settings_thinking_now, S.settings_thinking_now_words, D.s_brain),
    Setting("voice.hearing", Page.Voice, S.settings_voice_hearing, S.settings_voice_hearing_words, D.s_mic),
    Setting("bubble.preview", Page.Bubble, S.settings_bubble_preview, S.settings_bubble_preview_words, D.s_bubble),
    Setting("asking.rules", Page.Asking, S.settings_asking_rules, S.settings_asking_rules_words, D.s_shield),
    Setting("routines.list", Page.Routines, S.settings_routines_list, S.settings_routines_list_words, D.s_repeat),
    Setting("widgets.overview", Page.Widgets, S.settings_widgets_overview, S.settings_widgets_overview_words, D.s_grid),
    Setting("appearance.theme", Page.Appearance, S.settings_appearance_theme, S.settings_appearance_theme_words, D.s_sun),
    Setting("language.menus", Page.Language, S.settings_language_menus, S.settings_language_menus_words, D.s_globe),
    Setting("memory.notes", Page.Memory, S.settings_memory_notes, S.settings_memory_notes_words, D.s_notes),
    Setting("storage.keep", Page.Storage, S.settings_storage_keep, S.settings_storage_keep_words, D.s_history),
    Setting("leaves.requests", Page.Leaves, S.settings_leaves_requests, S.settings_leaves_requests_words, D.s_out),
    Setting("permissions.access", Page.Permissions, S.settings_permissions_access, S.settings_permissions_access_words, D.s_key),
    Setting("help.setup", Page.Help, S.settings_help_setup, S.settings_help_setup_words, D.s_help),
    Setting("asking.private", Page.Asking, S.settings_asking_private, S.settings_asking_private_words, D.s_lock),
    Setting("bubble.show", Page.Bubble, S.settings_bubble_show, S.settings_bubble_show_words, D.s_bubble),
    Setting("bubble.hide", Page.Bubble, S.settings_bubble_hide, S.settings_bubble_hide_words, D.s_hide),
    Setting("voice.answers", Page.Voice, S.settings_voice_answers, S.settings_voice_answers_words, D.s_speaker),
    Setting("voice.sounds", Page.Voice, S.settings_voice_sounds, S.settings_voice_sounds_words, D.s_bell),
    Setting("bubble.size", Page.Bubble, S.settings_bubble_size, S.settings_bubble_size_words, D.s_bubble),
    Setting("permissions.microphone", Page.Permissions, S.settings_permissions_microphone, S.settings_permissions_microphone_words, D.s_mic),
    Setting("voice.local", Page.Voice, S.settings_voice_local, S.settings_voice_local_words, D.s_mic),
    Setting("history.clear", Page.History, S.settings_history_clear, S.settings_history_clear_words, D.s_bin),
    Setting("sayings.stop", Page.Sayings, S.settings_sayings_stop, S.settings_sayings_stop_words, D.s_stop),
    Setting("bubble.hour", Page.Bubble, S.settings_bubble_hour, S.settings_bubble_hour_words, D.s_timer),
    Setting("bubble.side", Page.Bubble, S.settings_bubble_side, S.settings_bubble_side_words, D.s_sides),
    Setting("bubble.fade", Page.Bubble, S.settings_bubble_fade, S.settings_bubble_fade_words, D.s_bubble),
    Setting("bubble.tuck", Page.Bubble, S.settings_bubble_tuck, S.settings_bubble_tuck_words, D.s_tuck),
    Setting("bubble.assistant", Page.Bubble, S.assist_title, S.assist_words, D.s_mic),
    Setting("asking.yes", Page.Asking, S.settings_asking_yes, S.settings_asking_yes_words, D.s_shield),
    Setting("private.add", Page.Private, S.settings_private_add, S.settings_private_add_words, D.s_lock),
    Setting("private.websites", Page.Private, S.settings_private_websites, S.settings_private_websites_words, D.s_lock),
    Setting("routines.new", Page.Routines, S.settings_routines_new, S.settings_routines_new_words, D.s_plus),
    Setting("thinking.none", Page.Thinking, S.settings_thinking_none, S.settings_thinking_none_words, D.s_brain),
    Setting("thinking.server", Page.Thinking, S.settings_thinking_server, S.settings_thinking_server_words, D.s_brain),
    Setting("thinking.provider", Page.Thinking, S.settings_thinking_provider, S.settings_thinking_provider_words, D.s_brain),
    Setting("thinking.claude", Page.Thinking, S.settings_thinking_claude, S.settings_thinking_claude_words, D.s_brain),
    Setting("thinking.pictures", Page.Thinking, S.settings_thinking_pictures, S.settings_thinking_pictures_words, D.s_picture),
    Setting("server.address", Page.Server, S.settings_server_address, S.settings_server_address_words, D.s_brain),
    Setting("server.scan", Page.Server, S.settings_server_scan, S.settings_server_scan_words, D.s_grid),
    Setting("server.key", Page.Server, S.settings_server_key, S.settings_server_key_words, D.s_key),
    Setting("server.model", Page.Server, S.settings_server_model, S.settings_server_model_words, D.s_brain),
    Setting("server.pictures", Page.Server, S.settings_server_pictures, S.settings_server_pictures_words, D.s_picture),
    Setting("provider.provider", Page.Provider, S.settings_provider_provider, S.settings_provider_provider_words, D.s_brain),
    Setting("provider.key", Page.Provider, S.settings_provider_key, S.settings_provider_key_words, D.s_key),
    Setting("provider.model", Page.Provider, S.settings_provider_model, S.settings_provider_model_words, D.s_brain),
    Setting("claude.key", Page.Claude, S.settings_claude_key, S.settings_claude_key_words, D.s_key),
    Setting("claude.model", Page.Claude, S.settings_claude_model, S.settings_claude_model_words, D.s_brain),
    Setting("voice.destination", Page.Voice, S.settings_voice_destination, S.settings_voice_destination_words, D.s_mic),
    Setting("voice.language", Page.Voice, S.settings_voice_language, S.settings_voice_language_words, D.s_globe),
    Setting("voice.voice", Page.Voice, S.settings_voice_voice, S.settings_voice_voice_words, D.s_speaker),
    Setting("voice.server", Page.Voice, S.settings_voice_server, S.settings_voice_server_words, D.s_speaker),
    Setting("earsserver.address", Page.EarsServer, S.settings_earsserver_address, S.settings_earsserver_address_words, D.s_mic),
    Setting("voiceserver.address", Page.VoiceServer, S.settings_voiceserver_address, S.settings_voiceserver_address_words, D.s_speaker),
    Setting("appearance.wallpaper", Page.Appearance, S.settings_appearance_wallpaper, S.settings_appearance_wallpaper_words, D.s_sun),
    Setting("appearance.contrast", Page.Appearance, S.settings_appearance_contrast, S.settings_appearance_contrast_words, D.s_sun),
    Setting("appearance.text", Page.Appearance, S.settings_appearance_text, S.settings_appearance_text_words, D.s_sun),
    Setting("widgets.ask", Page.Widgets, S.settings_widgets_bar, S.settings_widgets_bar_words, D.s_grid),
    Setting("widgets.status", Page.Widgets, S.settings_widgets_status, S.settings_widgets_status_words, D.s_grid),
    Setting("widgets.talk", Page.Widgets, S.settings_widgets_talk, S.settings_widgets_talk_words, D.s_mic),
    Setting("widgets.routines", Page.Widgets, S.settings_widgets_routines, S.settings_widgets_routines_words, D.s_repeat),
    Setting("widgets.tile", Page.Widgets, S.settings_widgets_tile, S.settings_widgets_tile_words, D.s_grid),
    Setting("widgets.shortcuts", Page.Widgets, S.settings_widgets_shortcuts, S.settings_widgets_shortcuts_words, D.s_grid),
    Setting("memory.forget", Page.Memory, S.leaves_everything, S.settings_memory_forget_words, D.s_bin),
    Setting("permissions.service", Page.Permissions, S.settings_permissions_service, S.settings_permissions_service_words, D.s_key),
    Setting("permissions.notifications", Page.Permissions, S.settings_permissions_notifications, S.settings_permissions_notifications_words, D.s_bell),
    Setting("help.install", Page.Help, S.settings_help_install, S.settings_help_install_words, D.s_download),
    Setting("help.sayings", Page.Help, S.settings_help_sayings, S.settings_help_sayings_words, D.s_bubble),
    Setting("help.report", Page.Help, S.settings_help_report, S.settings_help_report_words, D.s_help),
    Setting("language.speech", Page.Language, S.settings_language_speech, S.settings_language_speech_words, D.s_globe),
    Setting("permissions.brightness", Page.Permissions, S.settings_permissions_brightness, S.settings_permissions_brightness_words, D.s_sun),
    Setting("permissions.quiet", Page.Permissions, S.settings_permissions_quiet, S.settings_permissions_quiet_words, D.s_bell),
    Setting("provider.pictures", Page.Provider, S.settings_provider_pictures, S.settings_provider_pictures_words, D.s_picture),
    Setting("widgets.answers", Page.Widgets, S.settings_widgets_answers, S.settings_widgets_answers_words, D.s_grid),
    Setting("widgets.names", Page.Widgets, S.settings_widgets_names, S.settings_widgets_names_words, D.s_repeat),
    // "Forget everything" is only how people look for it.
    Setting("help.delete", Page.Help, S.look_delete_all, S.settings_memory_forget, D.s_bin),
)

/** The row that a page is found by: the one that opens it, otherwise the first one on it. */
internal val leading: Map<Page, String> = settingsIndex.asReversed().associate { it.page to it.id } + mapOf(Page.HideIn to "bubble.hide", Page.AddPrivate to "private.add",
    Page.EarsServer to "voice.destination", Page.VoiceServer to "voice.server", Page.Sayings to "help.sayings", Page.Installing to "help.install", Page.Report to "help.report", Page.Private to "asking.private")

/** [titles]: what stands above the pages that it leads to. [english]: its name and those titles in English, because many people know the English words, whatever language they use. */
internal data class SettingResult(val setting: Setting, val name: String, val value: String, val terms: String, val titles: List<String> = emptyList(),
    val english: List<String> = emptyList(), val englishTerms: String = "")

internal fun settingResult(item: Setting, value: String, words: (Int) -> String, english: ((Int) -> String)?): SettingResult {
    val titles = leading.filterValues { it == item.id }.keys.map { it.title }
    return SettingResult(item, words(item.name), value, words(item.words), titles.map(words), english?.let { (titles + item.name).map(it) }.orEmpty(), english?.invoke(item.words).orEmpty())
}

private val marks = Regex("\\p{M}+")
private val spaces = Regex("[^\\p{L}\\p{N}]+")
internal fun searchWords(text: String): String = Normalizer.normalize(text.lowercase(), Normalizer.Form.NFD)
    .replace(marks, "").replace("’", "").replace("'", "").replace(spaces, " ").trim()

internal fun searchFillers(text: String): Set<String> =
    text.split(',').map(::searchWords).filter { it.isNotEmpty() }.toSet()

private fun rankOf(row: SettingResult, phrase: String, parts: List<String>): Int? {
    val name = searchWords(row.name)
    val terms = row.terms.split(',').map(::searchWords)
    val value = searchWords(row.value)
    val english = row.english.map(::searchWords)
    return when {
        name == phrase || row.titles.any { searchWords(it) == phrase } -> 0
        phrase == terms.first() -> 1
        phrase in terms || phrase in english -> 2
        name.startsWith(phrase) -> 3
        parts.all { it in name || terms.any { term -> it in term } } -> 4
        parts.all { it in name || it in value || terms.any { term -> it in term } } -> 5
        // Only from the start of a word: a few letters in the middle of an English one are chance.
        phrase in row.englishTerms.split(',').map(::searchWords) || phrase.length > 2 && english.any { text -> parts.all { part -> text.split(' ').any { it.startsWith(part) } } } -> 6
        else -> null
    }
}

/** All words must occur, in any order. Prefer phrases chosen by the translator to incidental matches in a current value.
 * Small filler words from the language resources may be left out when other words are present, never as the only word. */
internal fun findSettings(query: String, entries: List<SettingResult>, fillers: Set<String> = emptySet()): List<SettingResult> {
    val phrase = searchWords(query)
    if (phrase.isEmpty()) return emptyList()
    val parts = phrase.split(' ').distinct()
    val core = if (fillers.isEmpty()) parts else parts.filterNot { it in fillers }
    val trimmed = core.takeIf { it.isNotEmpty() && it.size < parts.size }
    val trimmedPhrase = trimmed?.joinToString(" ")
    return entries.mapNotNull { row ->
        val rank = rankOf(row, phrase, parts)
            ?: trimmed?.let { rankOf(row, trimmedPhrase!!, it)?.plus(7) }
            ?: return@mapNotNull null
        rank to row
    }.sortedBy { it.first }.map { it.second }
}
