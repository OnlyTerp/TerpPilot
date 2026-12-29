package com.onlyterp.terppilot.hands

import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.content.res.Resources
import java.util.Locale
import terp.core.Tongue

/** What Android itself calls Send, Delete or Cancel in the languages of this phone. Apps mostly use the same words. */
internal object AndroidWords {
    private const val SETTINGS = "com.android.settings"
    private val refuses = listOf("cancel", "no", "deny", "decline", "autofill_save_no", "autofill_save_never",
        "call_notification_decline_action", "sms_short_code_confirm_deny")
    private val safe = listOf("copy", "cut", "paste", "selectAll", "undo", "redo", "search_go", "searchview_description_search",
        "searchview_description_voice", "action_menu_overflow_description", "action_bar_up_description", "action_bar_home_description",
        "back_button_label", "close_button_text", "skip_button_label", "expand_button_content_description_collapsed",
        "expand_button_content_description_expanded", "floating_toolbar_open_overflow_description",
        "floating_toolbar_close_overflow_description", "call_notification_hang_up_action")
    private val grave = listOf("ime_action_send", "delete", "deleteText", "share", "allow", "accept", "report", "call_notification_answer_action",
        "notification_reply_button_accessibility", "lockscreen_emergency_call", "global_action_emergency", "global_action_power_off",
        "global_action_restart", "sms_short_code_confirm_allow")

    // The pages of Android's settings that can only be looked at from the row that leads there. Those that guard something are left out.
    private val leads = listOf("network_dashboard_title", "connected_devices_dashboard_title", "apps_dashboard_title", "configure_notification_settings",
        "sound_settings", "display_settings", "storage_settings", "power_usage_summary_title", "header_category_system", "about_settings", "firmware_version")

    // Of these, the page that lists what is connected. Each of those devices has the name its owner gave it.
    private val devices = listOf("connected_devices_dashboard_title")

    @Volatile private var last: Pair<String, Tongue>? = null

    // The names are not public. A phone without one of them has a word less, and the rules ask more often.
    @SuppressLint("DiscouragedApi")
    private fun words(resources: Resources, names: List<String>, pack: String = "android") = names.mapNotNull { name ->
        val id = resources.getIdentifier(name, "string", pack)
        try { if (id == 0) null else resources.getString(id).takeUnless { '%' in it } } catch (_: Resources.NotFoundException) { null }
    }

    /** Read again only when the user changed the languages of the phone. */
    fun of(context: Context): Tongue {
        val chosen = Resources.getSystem().configuration.locales
        val tags = chosen.toLanguageTags()
        last?.let { if (it.first == tags) return it.second }
        val locales = (0 until chosen.size()).map { chosen[it] }.ifEmpty { listOf(Locale.getDefault()) }
        val all = locales.map { locale ->
            context.createConfigurationContext(Configuration().apply { setLocale(locale) }).resources
        }
        val settings = try { context.createPackageContext(SETTINGS, 0) } catch (_: PackageManager.NameNotFoundException) { null }
        fun pages(names: List<String>) = locales.flatMap { locale ->
            settings?.createConfigurationContext(Configuration().apply { setLocale(locale) })?.let { words(it.resources, names, SETTINGS) }.orEmpty()
        }
        return Tongue(locales.map { it.language }, all.flatMap { words(it, refuses) }, all.flatMap { words(it, safe) }, all.flatMap { words(it, grave) }, pages(leads), pages(devices))
            .also { last = tags to it }
    }
}
