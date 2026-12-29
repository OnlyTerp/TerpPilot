package com.onlyterp.terppilot.draw

import android.Manifest.permission.RECORD_AUDIO
import android.app.Application
import android.content.Context
import android.content.pm.PackageManager
import androidx.compose.ui.semantics.SemanticsProperties
import com.onlyterp.terppilot.ui.PREFERS
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowSpeechRecognizer
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.Page
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.Settings

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class SetupExampleTest {
    @Test fun continuingAfterRefusalRemembersTyping() {
        Stage.set(Look(dpi = 160))
        val app = Terp.here
        val saved = app.getSharedPreferences("permission_requests", Context.MODE_PRIVATE)
        app.settings.all = Settings.All(welcomed = true)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        shadowOf(app as Application).denyPermissions(RECORD_AUDIO)
        for (before in listOf(false, true)) {
            saved.edit().clear().putBoolean(RECORD_AUDIO, before).commit()
            val page = Acting.page(Page.Setup, "3")
            try {
                page.tap(S.setup_talk_allow)
                val activity = page.control.get()
                val request = shadowOf(activity).lastRequestedPermission
                activity.onRequestPermissionsResult(request.requestCode, request.requestedPermissions, intArrayOf(PackageManager.PERMISSION_DENIED))
                page.wait(S.setup_talk_continue)
                assertFalse(saved.getBoolean(PREFERS, false))
                page.tap(S.setup_talk_continue)
                assertTrue(saved.getBoolean(PREFERS, false))
                assertNull(page.says(S.setup_talk_continue))
            } finally { page.close(); saved.edit().clear().commit() }
        }
    }

    @Test fun theSumDoesNotKeepTheTimersError() {
        Stage.set(Look(dpi = 160))
        Stage.connected(true)
        val app = Terp.here
        app.settings.all = Settings.All(welcomed = true)
        app.look.change { it.copy(showBubble = false) }
        val page = Acting.page(Page.Setup, "5")
        try {
            with(page) {
                assertEquals(listOf(app.getString(S.setup_try_timer)), typed())
                type("Set a timer for five minutes")
                tap(S.setup_try_do)
                assertTrue(SemanticsProperties.Error in fields().single().config)
                Stage.connected(false)
                settle()
                assertEquals(listOf(app.getString(S.setup_try_sum)), typed())
                assertFalse(SemanticsProperties.Error in fields().single().config)
            }
        } finally { page.close(); Stage.connected(false) }
    }

    /** Home says it once more only to somebody who has not seen it here. */
    @Test fun goingOnAfterACutOffExerciseIsEnough() {
        Stage.set(Look(dpi = 160))
        Stage.connected(true)
        val app = Terp.here
        app.settings.all = Settings.All(welcomed = true)
        app.unfinished.cut.value = true
        val page = Acting.page(Page.Setup, "5")
        try {
            page.wait(S.home_cut)
            page.tap(S.setup_continue)
            page.wait(S.home_title)
            assertNull(page.says(S.home_cut))
        } finally { page.close(); Stage.connected(false); app.unfinished.seen() }
    }
}
