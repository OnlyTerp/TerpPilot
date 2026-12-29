package com.onlyterp.terppilot

import android.app.LocaleManager
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import com.onlyterp.terppilot.hands.phoneLocales
import java.util.Locale

internal val menuTags = listOf("ar", "da", "de", "en", "es", "fr", "hi", "id", "it", "ja", "ko", "nb", "nl", "pl", "pt", "ru", "sv", "tr", "uk", "vi", "zh-CN")

/** Call on the original context when building a bubble, widget, notification or answer. Android 13 and later know the language of the app, but what isn't a page can still have the phone's. */
internal fun Context.spoken(): Context {
    val chosen = menuTag().takeIf { it.isNotBlank() }?.let(Locale::forLanguageTag) ?: return this
    if (Build.VERSION.SDK_INT >= 33 && resources.configuration.locales[0].language == chosen.language) return this
    return createConfigurationContext(Configuration().apply { setLocale(chosen) })
}

internal fun Context.menuTag(): String = if (Build.VERSION.SDK_INT >= 33)
    getSystemService(LocaleManager::class.java).applicationLocales[0]?.toLanguageTag().orEmpty()
else Terp.here.look.all.menus.takeIf { it in menuTags }.orEmpty()

/** Before Android 13 the app kept the chosen language itself. Android does since then, and after its own update it knows of none. Only once: later the choice there counts, also if it is none. */
internal fun Terp.handOverMenus() {
    if (Build.VERSION.SDK_INT < 33 || look.all.menus.isEmpty()) return
    try {
        val android = getSystemService(LocaleManager::class.java)
        if (android.applicationLocales.isEmpty && look.all.menus in menuTags) android.applicationLocales = LocaleList.forLanguageTags(look.all.menus)
        look.change { it.copy(menus = "") }
    } catch (_: Exception) { /* It is still there for the next start. */ }
}

internal fun Context.phoneLocale(): Locale {
    val locales = phoneLocales()
    return (0 until locales.size()).firstNotNullOfOrNull { supportedMenu(locales[it]) } ?: Locale.ENGLISH
}

internal fun supportedMenu(locale: Locale): Locale? = locale.takeIf { here ->
    menuTags.any { Locale.forLanguageTag(it).language == here.language } &&
        (here.language != "zh" || here.country !in listOf("HK", "TW", "MO") && here.script != "Hant")
}

internal fun Context.menuLocale(): Locale = menuTag().takeIf { it.isNotBlank() }?.let(Locale::forLanguageTag) ?: phoneLocale()
