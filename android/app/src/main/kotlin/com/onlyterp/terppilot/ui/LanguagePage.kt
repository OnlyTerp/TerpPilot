package com.onlyterp.terppilot.ui

import android.app.LocaleManager
import android.content.Intent
import android.os.Build
import android.os.LocaleList
import android.provider.Settings
import android.text.BidiFormatter
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.intl.LocaleList as SpokenIn
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.*
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.voice.*
import kotlinx.coroutines.launch
import java.text.Normalizer
import java.util.Locale

@Composable internal fun LanguagePage(ui: Pages) {
    val context = LocalContext.current
    if (ui.place.what == "menus") {
        Languages(ui, SpeechPacks(Pack.READY), {}, {})
        return
    }
    val language = ui.settings.language.ifBlank { context.menuLocale().toLanguageTag() }
    var check by remember { mutableIntStateOf(0) }
    val service = remember(language, ui.refresh, check) { SpeechPacksOnPhone(context, ui.settings.copy(language = language)) }
    var packs by remember(service) { mutableStateOf(SpeechPacks(Pack.CHECKING)) }
    DisposableEffect(service) { onDispose { service.close() } }
    LaunchedEffect(service) { packs = service.check() }
    Languages(ui, packs, download = { packs = packs.copy(state = service.download(packs.tag) { packs = packs.copy(state = it) }) }, again = { check++ })
}

private fun String.searchable() = Normalizer.normalize(lowercase().trim(), Normalizer.Form.NFD).filterNot { it.category == CharCategory.NON_SPACING_MARK }

internal fun languageName(tag: String, inLanguage: Locale = Locale.forLanguageTag(tag)): String {
    val locale = Locale.forLanguageTag(tag)
    val name = if (tag in menuTags) locale.getDisplayLanguage(inLanguage) else locale.getDisplayName(inLanguage)
    return name.replaceFirstChar { if (it.isLowerCase()) it.titlecase(inLanguage) else it.toString() }
}

/** A voice for English can't say "日本語". So TalkBack hears the name in the language of the page first, and then its own one, which is marked as such. */
private fun heard(tag: String, here: Locale): AnnotatedString? {
    if (tag.isBlank()) return null
    val own = languageName(tag)
    val known = languageName(tag, here)
    return buildAnnotatedString {
        if (known != own) append("$known, ")
        withStyle(SpanStyle(localeList = SpokenIn(tag))) { append(own) }
    }
}

internal fun matchesLanguage(tag: String, query: String, inLanguage: Locale): Boolean {
    val wanted = query.searchable()
    return listOf(languageName(tag), languageName(tag, inLanguage), tag).any { wanted in it.searchable() }
}

@Composable internal fun Languages(ui: Pages, packs: SpeechPacks, download: () -> Unit, again: () -> Unit) {
    val context = LocalContext.current
    val activity = LocalActivity.current
    val here = LocalConfiguration.current.locales[0]
    val phone = context.phoneLocale()
    var menus by remember(here, ui.refresh) { mutableStateOf(context.menuTag()) }
    val speaking = ui.settings.language
    val language = speaking.ifBlank { menus.ifBlank { phone.toLanguageTag() } }
    val menuTitle = words(S.look_menus)
    val speakTitle = words(S.look_speak)
    val followPhone = words(S.look_like_phone, phone.getDisplayLanguage(here))
    val followApp = words(S.look_like_app, Locale.forLanguageTag(menus.ifBlank { phone.toLanguageTag() }).getDisplayLanguage(here))
    val failure = words(S.look_language_failed)
    val changed = words(S.look_language_changed)
    val speechChanged = words(S.look_speech_changed)
    val undo = words(S.undo)
    val status: @Composable () -> Unit = { SpeechStatus(ui, packs.state, Locale.forLanguageTag(language).getDisplayLanguage(here), download, again) }
    fun changeMenus(tag: String) {
        try {
            if (Build.VERSION.SDK_INT >= 33) context.getSystemService(LocaleManager::class.java).applicationLocales = LocaleList.forLanguageTags(tag)
            else {
                ui.look { it.copy(menus = tag) }
                if (ui.app.look.all.menus != tag) return
                activity?.recreate()
            }
            menus = tag
        } catch (_: RuntimeException) {
            ui.show(failure, failed = true)
        }
    }
    SideEffect { ui.restoreMenus = ::changeMenus }
    val extras = remember(packs.languages, speaking) {
        val known = menuTags.map { Locale.forLanguageTag(it).language }.toSet()
        (listOf(speaking) + packs.languages).filter { it.isNotEmpty() && it.length <= 35 && Locale.forLanguageTag(it).language.isNotEmpty() }
            .filter { it == speaking || Locale.forLanguageTag(it).language !in known }.distinct()
    }
    when (ui.place.what) {
        "menus" -> LanguageList(ui, menuTitle, followPhone, menus, menuTags) { tag ->
            if (menus != tag) {
                val old = menus
                changeMenus(tag)
                if (menus == tag) ui.show(changed, undoLabel = undo, current = { menuTag() == tag }) { restoreMenus(old) }
            }
        }
        "speak" -> LanguageList(ui, speakTitle, followApp, speaking, (menuTags + extras).distinct(), status) { tag ->
            if (speaking != tag) ui.change(speechChanged) { it.copy(language = tag) }
        }
        else -> Sheet(ui, words(S.look_language)) {
            Rows({
                Line(menuTitle, if (menus.isBlank()) followPhone else languageName(menus), D.s_globe, modifier = Modifier.found(ui, "language.menus")) { ui.open(Page.Language, "menus") }
            }, {
                Line(speakTitle, if (speaking.isBlank()) followApp else languageName(speaking), D.s_mic, modifier = Modifier.found(ui, "language.speech")) { ui.open(Page.Language, "speak") }
            })
            status()
        }
    }
}

@Composable private fun LanguageList(ui: Pages, title: String, follow: String, chosen: String, tags: List<String>, below: @Composable () -> Unit = {}, choose: (String) -> Unit) {
    val here = LocalConfiguration.current.locales[0]
    val focus = LocalFocusManager.current
    val scope = rememberCoroutineScope()
    val scroll = rememberScrollState()
    var query by rememberSaveable { mutableStateOf("") }
    // Another language makes the page anew.
    var picked by rememberSaveable { mutableStateOf(false) }
    val results = remember(query, tags, here) { tags.filter { matchesLanguage(it, query, here) } }
    fun pick(tag: String) {
        focus.clearFocus()
        query = ""
        picked = true
        scope.launch { scroll.scrollTo(0) }
        choose(tag)
    }
    Sheet(ui, title, scroll = scroll) {
        Entry(words(S.look_search), query, { query = it }, named = false, keys = KeyboardOptions(imeAction = ImeAction.Search),
            actions = KeyboardActions(onSearch = { focus.clearFocus() }), sign = if (large) null else D.s_search, shape = searchShape)
        Results(results.size, query.isNotBlank())
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Card(pad = 0.dp, chosen = true) {
                ChoiceLine(if (chosen.isBlank()) follow else languageName(chosen), true, modifier = landsHere(picked) { picked = false }, spoken = heard(chosen, here)) { pick(chosen) }
            }
            below()
            if (results.isEmpty()) Body(words(S.look_no_language), Modifier.padding(16.dp).semantics { liveRegion = LiveRegionMode.Polite })
            val others = listOfNotNull("".takeIf { chosen.isNotBlank() && query.isBlank() }) + results.filter { it != chosen }
            if (others.isNotEmpty()) Rows(*others.map { tag ->
                @Composable { ChoiceLine(if (tag.isBlank()) follow else languageName(tag), false, spoken = heard(tag, here)) { pick(tag) } }
            }.toTypedArray())
        }
    }
}

@Composable private fun SpeechStatus(ui: Pages, state: Pack, name: String, download: () -> Unit, again: () -> Unit) {
    val context = LocalContext.current
    if (state == Pack.READY || state == Pack.SERVER) return
    val help = words(S.look_speech_help)
    val direction = BidiFormatter.getInstance(LocalConfiguration.current.locales[0])
    Box(Modifier.fillMaxWidth().padding(vertical = 8.dp).semantics { liveRegion = LiveRegionMode.Polite }) {
        when (state) {
            Pack.CHECKING -> Row(Modifier.padding(16.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
                Turning(tones.green)
                Body(words(S.look_checking))
            }
            Pack.DOWNLOAD -> Notice(direction.unicodeWrap(words(S.look_missing, name)), button = words(S.look_download), click = download)
            Pack.PENDING -> Notice(direction.unicodeWrap(words(S.look_pending, name)), button = words(S.look_again), click = again)
            Pack.SCHEDULED -> Notice(direction.unicodeWrap(words(S.brain_scheduled, name)), button = words(S.look_again), click = again)
            Pack.SETTINGS -> Notice(direction.unicodeWrap(words(S.look_check_settings, name)), button = words(S.look_open_speech)) {
                try { context.startActivity(Intent(Settings.ACTION_VOICE_INPUT_SETTINGS)) }
                catch (_: RuntimeException) { ui.show(help, failed = true) }
            }
            Pack.UNAVAILABLE -> Notice(direction.unicodeWrap(words(S.look_unavailable, name)), button = words(S.look_other_ways)) { ui.open(Page.Voice) }
            Pack.FAILED -> Notice(words(S.look_check_failed), button = words(S.look_again), failed = true, click = again)
        }
    }
}
