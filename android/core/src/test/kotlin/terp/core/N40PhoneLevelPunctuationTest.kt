package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class N40PhoneLevelPunctuationTest {
    @Test fun phoneLevelAcceptsSingleSentenceEndingPunctuation() {
        val cases = listOf(
            "手机音量 40。",
            "手机音量 40%。",
            "手机音量 40！",
            "휴대전화 볼륨 40.",
            "휴대전화 볼륨 40!",
            "फ़ोन का वॉल्यूम 40।",
            "telefonens lydstyrke på 40.",
            "telefonens lydstyrke 40%.",
            "mobilens volym 40.",
            "telefonvolumet på 40.",
            "głośność telefonu 40.",
            "telefon sesi 40.",
            "مستوى صوت الهاتف 40.",
            "volume ponsel 40."
        )
        for (phrase in cases) {
            assertEquals(phrase, 40, Answers.phoneLevel(phrase))
        }
    }

    @Test fun gateAllowsPunctuatedPhoneVolumeClarification() {
        val rows = listOf(Row(1, Kind.FIELD, "Music volume", "7"), Row(2, Kind.FIELD, "Voice volume", "8"))
        val screen = FakePhone(rows)
        val step = Step("do" to "phone", "act" to "volume", "to" to 40)
        val recent = listOf("user: Set volume to 40", "assistant: Which volume?")

        for (goal in listOf("手机音量 40。", "휴대전화 볼륨 40.", "फ़ोन का वॉल्यूम 40।", "telefonens lydstyrke på 40.")) {
            assertFalse(goal, Gate.needsField(step, screen, goal, recent, stopped = false))
        }
        // Questions and ellipses must still be rejected by the gate.
        for (bad in listOf("手机音量 40？", "telefonens lydstyrke 40?", "手机音量 40...")) {
            assertTrue(bad, Gate.needsField(step, screen, bad, recent, stopped = false))
        }
    }

    @Test fun phoneLevelRejectsQuestionsEllipsesDecimalsAndOutOfRange() {
        val rejected = listOf(
            "手机音量 40？",
            "telefonens lydstyrke 40?",
            "휴대전화 볼륨 40?",
            "手机音量 40...",
            "telefonens lydstyrke 40..",
            "telefonens lydstyrke 40.5",
            "手机音量 101。",
            "volume 40."
        )
        for (phrase in rejected) {
            assertNull(phrase, Answers.phoneLevel(phrase))
        }
    }
}
