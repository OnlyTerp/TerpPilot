package terp.core

import org.junit.Assert.*
import org.junit.Test

class EverydayPhoneTest {
    @Test fun draftsCannotBeSentThroughTheButtonOrKeyboard() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Message", value = "On the way"),
            Row(2, Kind.BUTTON, "Send")), "Messages", "com.google.android.apps.messaging").apply { focus = 1 }
        val click = Step("do" to "click", "id" to 2)
        for (goal in listOf("Compose a text to Sam", "Could you compose an SMS saying On the way?",
            "Open the conversation and draft a reply", "Write hello in the chat, draft only.",
            "Write a message, leave it unsent", "Hey Terp, draft a text", "Please write me a draft", "Draft a message")) {
            for (step in listOf(click, Step("do" to "key", "keys" to "enter")))
                assertEquals(goal, Line.Key.RULED_OUT_SEND, Gate.ruledOutLine(step, phone, goal)?.key)
        }
        assertNull(Gate.ruledOutLine(click, phone, "Compose a text to Sam and send it"))
        assertNotNull(Gate.riskPrompt(click, phone))
    }

    @Test fun repostAndRetweetNeedApprovalAndRespectAnExplicitNo() {
        for ((label, code) in listOf("Retweet" to "", "Repost" to "", "" to "com.twitter.android:id/retweet")) {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label, code = code)), "X", "com.twitter.android")
            val click = Step("do" to "click", "id" to 1)
            assertNotNull(label + code, Gate.riskPrompt(click, phone))
            for (no in listOf("Don't repost it", "Never retweet it", "Read the feed without posting"))
                assertNotNull(no, Gate.ruledOutLine(click, phone, no))
        }
    }

    @Test fun matchingAFormerNameDoesNotOverrideInstalledApps() {
        val current = AppInfo("X", "com.twitter.android")
        val old = current.copy(name = "Twitter")
        val other = AppInfo("Twitter", "example.other")
        assertEquals(current, Words.app("Twitter", listOf(current)))
        assertEquals(old, Words.app("X", listOf(old)))
        assertEquals(current, Words.app("X/Twitter", listOf(current)))
        assertEquals(other, Words.app("Twitter", listOf(other, current)))
        assertNull(Words.app("Twitter", listOf(current.copy(pack = "example.unknown"))))
        assertNull(Words.app("com.twitter.android", listOf(other)))
        assertTrue(Reflexes.launchOnly("Open Twitter"))
    }

    @Test fun mixedHalfHoursKeepBothParts() {
        assertNull(Reflexes.read("timer for a and a half minutes", null, emptyList()))
        for ((text, seconds) in listOf("1 and a half hours" to 5400, "two and a half hours" to 9000,
            "a half hour" to 1800, "half an hour" to 1800, "a half hour and ten minutes" to 2400)) {
            val step = (Reflexes.read("Set a timer for $text", null, emptyList()) as? Move.Do)?.steps?.singleOrNull()
            assertEquals(text, "timer", step?.act)
            assertEquals(text, seconds, step?.raw?.get("seconds")?.toString()?.toIntOrNull())
        }
    }
}
