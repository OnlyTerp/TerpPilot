package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.role.RoleManager
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.Shadows.shadowOf
import terp.core.Settings

/** On a split screen Android's settings are beside TerpPilot. Its page is never paused, and only loses the focus and gets it back. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class BesideSettingsTest {
    private val app get() = Terp.here

    /** One test: Compose has one dispatcher for the whole process. */
    @Test fun whatIsChangedThereIsTrueHereWithTheFocus() {
        Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        val permissions = shadowOf(app as Application)
        permissions.denyPermissions(Manifest.permission.RECORD_AUDIO)
        fun Acting<*>.beside(change: () -> Unit) {
            control.windowFocusChanged(false); settle()
            change()
            settle()
            control.windowFocusChanged(true); settle()
        }
        val manager = app.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(Notices.WORK, "work", NotificationManager.IMPORTANCE_LOW))
        fun channel(level: Int) { manager.getNotificationChannel(Notices.WORK).importance = level }
        val off = app.getString(S.notice_working)

        val page = Acting.page(Page.Permissions)
        assertNull("all kinds are on", page.says(off))
        page.beside { channel(NotificationManager.IMPORTANCE_NONE) }
        assertNotNull("a kind of notification: ${page.texts()}", page.says(off))
        for ((title, id) in listOf(S.notice_listening to Notices.MICROPHONE, S.notice_working to Notices.WORK, S.bubble_channel_questions to Notices.QUESTIONS)) {
            page.tap(title)
            val intent = shadowOf(app as Application).nextStartedActivity
            assertEquals(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS, intent.action)
            assertEquals(id, intent.getStringExtra(android.provider.Settings.EXTRA_CHANNEL_ID))
        }
        page.beside { channel(NotificationManager.IMPORTANCE_LOW) }
        assertNull(page.says(off))
        val rows = page.texts()
        page.beside { permissions.grantPermissions(Manifest.permission.RECORD_AUDIO) }
        assertNotEquals("the microphone", rows, page.texts())
        page.close()

        val roles = app.getSystemService(RoleManager::class.java)
        shadowOf(roles).addAvailableRole(RoleManager.ROLE_ASSISTANT)
        val bubble = Acting.page(Page.Bubble)
        assertNotNull(bubble.says(S.assist_off))
        bubble.beside { shadowOf(roles).addHeldRole(RoleManager.ROLE_ASSISTANT) }
        assertNotNull("the assistant", bubble.says(S.assist_on))
        bubble.close()
    }
}
