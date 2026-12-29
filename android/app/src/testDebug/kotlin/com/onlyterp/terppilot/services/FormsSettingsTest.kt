package com.onlyterp.terppilot.services

import android.content.Intent
import android.provider.Settings
import com.onlyterp.terppilot.hands.Page
import org.junit.Assert.*
import org.junit.Test
import terp.core.Trouble

class FormsSettingsTest {
    @Test fun `settings pages resolve standard Android actions including security default apps and battery fallback`() {
        assertEquals(listOf(Settings.ACTION_SETTINGS), settingsActions(""))
        assertEquals(listOf(Settings.ACTION_SECURITY_SETTINGS), settingsActions("security"))
        assertEquals(listOf(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS), settingsActions("default apps"))
        assertEquals(listOf(Settings.ACTION_SOUND_SETTINGS), settingsActions("sound"))
        assertEquals(listOf(Settings.ACTION_DEVICE_INFO_SETTINGS), settingsActions("about phone"))
        assertEquals(listOf(Settings.ACTION_WIRELESS_SETTINGS), settingsActions("network"))
        assertEquals(listOf(Settings.ACTION_DISPLAY_SETTINGS), settingsActions("display"))
        assertEquals(
            listOf(Intent.ACTION_POWER_USAGE_SUMMARY, Settings.ACTION_BATTERY_SAVER_SETTINGS),
            settingsActions("battery")
        )
        for (bad in listOf(null, "device care", "developer", "unknown")) {
            assertThrows(bad.toString(), Trouble::class.java) { settingsActions(bad) }
        }
    }

    @Test fun `a page of Settings is open when its title says so or its window is new`() {
        val settings = "com.android.settings"
        fun shown(title: String, fresh: Boolean, pack: String = settings, label: String = "Wi-Fi", closed: String? = null, browser: Boolean = false) =
            opened(pack, Page("Settings", title, "", browser, closed), fresh, settings, label)
        assertTrue("reused", shown("Sound & vibration", false, label = "sound & vibration"))
        assertTrue("another heading", shown("Internet", true))
        assertFalse("the page before", shown("Internet", false))
        assertTrue("handed over", shown("Security & privacy", true, "com.google.android.permissioncontroller", "Privacy"))
        assertFalse("another app", shown("Wi-Fi", true, "com.example.wifi"))
        assertFalse("only the name of the app", shown("Settings", true))
        assertFalse(shown("", true))
        assertFalse(shown("Wi-Fi", true, closed = "Private"))
        assertFalse(shown("Wi-Fi", true, browser = true))
        assertTrue(hidden("Security & privacy", "Privacy"))
        for ((heading, label) in listOf("" to "Privacy", "Security" to "Privacy", "Privacy" to "", "Passwords and accounts" to "Accounts", "My bank" to "Sound"))
            assertFalse("$heading / $label", hidden(heading, label))
    }
}
