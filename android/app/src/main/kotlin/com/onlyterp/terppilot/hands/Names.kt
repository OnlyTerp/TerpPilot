package com.onlyterp.terppilot.hands

import android.app.LocaleManager
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.ComponentInfo
import android.content.pm.PackageItemInfo
import android.content.res.Configuration
import android.content.res.Resources
import android.os.Build
import android.os.LocaleList
import java.util.concurrent.ConcurrentHashMap

/** The languages of the phone, whatever was chosen for TerpPilot. */
internal fun Context.phoneLocales(): LocaleList =
    if (Build.VERSION.SDK_INT >= 33) getSystemService(LocaleManager::class.java).systemLocales else Resources.getSystem().configuration.locales

private val labels = ConcurrentHashMap<String, String>()

/** The name as it stands on the phone, under an icon or over a page. With a language of its own, TerpPilot gets it from Android in that one: "Clock" where the phone says "Uhr". */
internal fun Context.phoneLabel(info: PackageItemInfo): String {
    val mine = info.loadLabel(packageManager).toString()
    val phone = phoneLocales()
    if (phone.isEmpty || phone.toLanguageTags() == resources.configuration.locales.toLanguageTags()) return mine
    val app = (info as? ComponentInfo)?.applicationInfo ?: info as? ApplicationInfo ?: return mine
    val named = if (info.labelRes != 0 || info.nonLocalizedLabel != null) info else app
    if (named.labelRes == 0 || named.nonLocalizedLabel != null) return mine
    // The place of an app changes with every update, and so do its numbers.
    val key = "${app.sourceDir} ${named.labelRes} ${phone.toLanguageTags()}"
    return labels[key] ?: try {
        createPackageContext(app.packageName, 0).createConfigurationContext(Configuration().apply { setLocales(phone) }).getString(named.labelRes).also { labels[key] = it }
    } catch (_: Exception) { mine }
}
