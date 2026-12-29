package com.onlyterp.terppilot

import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import terp.core.*

@RunWith(RobolectricTestRunner::class) @Config(sdk = [36], application = android.app.Application::class)
class NoticesTest {
    private val context get() = RuntimeEnvironment.getApplication()
    private val steps = listOf(Event.Did("Opened Messages", act = "open"), Event.Did("Wrote “I am late” to Priya", act = "type"))
    private val secret = View(View.Mode.WORKING, heard = "Text Priya that I am late", steps = steps, answer = "Priya is in Rome", run = 7)
    private fun all(n: Notification): String = listOfNotNull(n, n.publicVersion).joinToString("|") { one ->
        one.extras.keySet().joinToString { one.extras.get(it).toString() } + one.tickerText + one.actions.orEmpty().joinToString { it.title }
    }
    @Test fun waitingForAFirstStepDoesNotClaimToReadTheScreen() {
        val n = Notices(context).build(Notices.now(secret.copy(steps = emptyList()))!!)
        assertEquals("Working", n.extras.getString(Notification.EXTRA_TITLE))
        assertNull(n.extras.getString(Notification.EXTRA_TEXT))
    }

    private fun titles(n: Notification) = n.actions.orEmpty().map { it.title.toString() }

    @Test fun `nothing of a request stands in it, locked or not`() {
        for (view in listOf(secret, secret.copy(mode = View.Mode.ASKING, question = "Send this to Priya?"))) {
            val text = all(Notices(context).build(Notices.now(view)!!))
            for (word in listOf("Priya", "Messages", "late", "Rome", "Send this")) assertFalse(word, word in text)
        }
    }

    @Test fun `it works, says a general step and can be stopped, also on the lock screen`() {
        val n = Notices(context).build(Notices.now(secret)!!)
        assertEquals("Working", n.extras.getString(Notification.EXTRA_TITLE))
        assertEquals("Typing", n.extras.getString(Notification.EXTRA_TEXT))
        assertEquals(listOf("Stop"), titles(n))
        assertEquals("Unlock to open TerpPilot", n.publicVersion.extras.getString(Notification.EXTRA_TEXT))
        assertEquals(listOf("Stop"), titles(n.publicVersion))
        assertEquals(Notification.VISIBILITY_PRIVATE, n.visibility)
    }

    @Test fun `a question can only be opened from it`() {
        val n = Notices(context).build(Notices.now(secret.copy(mode = View.Mode.ASKING, question = "Send?"))!!)
        assertEquals(Notices.QUESTIONS, n.channelId)
        val channel = context.getSystemService(NotificationManager::class.java).getNotificationChannel(n.channelId)
        assertEquals(NotificationManager.IMPORTANCE_DEFAULT, channel.importance)
        assertNull(channel.sound)
        assertEquals(listOf("Open"), titles(n))
        assertTrue(titles(n.publicVersion).isEmpty())
        // It leads back to the card over the app, and is no answer.
        assertTrue(n.actions.all { it.remoteInputs == null && it.actionIntent.isBroadcast })
        assertEquals(listOf(Notices.Show::class.java.name, Notices.Show::class.java.name),
            listOf(n.actions.single().actionIntent, n.contentIntent).map { shadowOf(it).savedIntent.component!!.className })
        assertTrue(n.publicVersion.contentIntent.isActivity)
    }

    @Test fun `it is there only while something runs`() {
        for (mode in listOf(View.Mode.IDLE, View.Mode.LISTENING, View.Mode.DONE)) assertNull(Notices.now(secret.copy(mode = mode)))
    }

    @Test fun `each Stop names its own request and nobody else can change it`() {
        val one = Notices.stopping(context, 1)
        val two = Notices.stopping(context, 2)
        assertNotEquals(one, two)
        assertEquals(listOf(1, 2), listOf(one, two).map { shadowOf(it).savedIntent.getIntExtra("run", 0) })
        assertTrue(shadowOf(one).flags and PendingIntent.FLAG_IMMUTABLE != 0)
    }
}
