package com.onlyterp.terppilot.draw

import android.app.NotificationManager
import android.content.Intent
import android.os.Looper
import android.view.inspector.WindowInspector
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.bubble.CardWindow
import com.onlyterp.terppilot.ui.Assistant
import com.onlyterp.terppilot.ui.bubbleAway
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import terp.core.*
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class BubbleGapsTest {
    @Test fun theMenuCannotHideThePreviousApp() = Stage.use(Scene("Menu"), Look(dpi = 160)) {
        show(View(View.Mode.WORKING, run = 1))
        front(MESSAGES); hold()
        front(SHOP)
        tap(S.bubble_hide_here)
        assertTrue(app.look.all.hidden.isEmpty())
        assertTrue(there(S.bubble_hide_here))
        // The service cannot identify the window now.
        tap(S.bubble_hide_here)
        assertTrue(app.look.all.hidden.isEmpty())
    }

    @Test fun theAssistantCoversAnEarlierAnswerUntilItCloses() = Stage.use(Scene("Assistant"), Look(dpi = 160)) {
        fun answer() = WindowInspector.getGlobalWindowViews().any { it is CardWindow }
        show(View(View.Mode.DONE, outcome = Outcome(Status.ANSWER, "A long answer. ".repeat(30))))
        assertTrue(answer())
        val assistant = Acting(Assistant::class.java, Intent())
        try {
            assistant.wait(S.home_type)
            assertFalse(answer())
        } finally { assistant.close() }
        assertTrue(answer())
    }

    @Test fun changingStepsDoesNotPostponeStop() {
        val app = Terp.here
        val manager = app.getSystemService(NotificationManager::class.java)
        val view = MutableStateFlow(View())
        val watch = Notices(app).follow(CoroutineScope(Dispatchers.Main), view)
        fun notice() = manager.activeNotifications.singleOrNull { it.notification.channelId == Notices.WORK }?.notification
        fun step(act: String) {
            view.value = View(View.Mode.WORKING, steps = listOf(Event.Did("Done", act = act)), run = 7)
            shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(400))
        }
        step("open"); step("scroll")
        assertNull(notice())
        step("open"); step("scroll")
        assertEquals(app.getString(S.notice_stop), notice()?.actions?.single()?.title)
        view.value = View(View.Mode.ASKING, question = "Send?", run = 8)
        shadowOf(Looper.getMainLooper()).idle()
        assertTrue(manager.activeNotifications.any { it.notification.channelId == Notices.QUESTIONS })
        watch.cancel()
    }

    @Test fun returningAfterSleepEndsTheHourAtOnce() {
        Stage.clock()
        val control = Robolectric.buildActivity(ComponentActivity::class.java).setup()
        var now = 1L
        var hidden = false
        control.get().setContent { hidden = bubbleAway(60_000L) { now } }
        Stage.settle()
        assertTrue(hidden)
        control.pause()
        now = 60_001L
        control.resume()
        Stage.settle()
        assertFalse(hidden)
        control.pause().stop().destroy()
    }
}
