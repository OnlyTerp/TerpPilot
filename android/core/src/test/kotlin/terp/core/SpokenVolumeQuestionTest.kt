package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class SpokenVolumeQuestionTest {
    private val fields = listOf(Row(1, Kind.FIELD, "Music volume"), Row(2, Kind.FIELD, "Voice volume"))

    @Test fun clarifySpokenLevelsThenUseOnlyTheConfirmedAmount() = runBlocking {
        for ((words, level) in listOf("Set volume to fifty percent" to 50, "Set the volume to half" to 50,
            "Turn the volume down to 40%" to 40, "Set volume to 40 per cent" to 40, "Set volume to 40% please" to 40,
            "Turn the sound up to twenty" to 20, "Set volume to 40%" to 40)) {
            val phone = FakePhone(fields).apply { onServe = { "Done." } }
            val pilot = Pilot(phone, phone, { null }, { null }, { false })
            val asked = pilot.run(words)
            assertEquals(words, Status.ASK, asked.status)
            assertEquals(words, Line.Key.CLARIFY_VOLUME.english, asked.english)
            assertTrue(words, phone.served.isEmpty())
            val answer = pilot.run("phone volume", listOf("user: $words", "assistant: ${asked.english}"))
            assertEquals(words, Status.DONE, answer.status)
            assertEquals(words, listOf(Step("do" to "phone", "act" to "volume", "to" to level)), phone.served)
        }
    }

    @Test fun aSecondCommandDoesNotResolveTheVolumeChoice() = runBlocking {
        for (words in listOf("Set volume to thirty percent and go home", "Set volume to 30 percent and go home")) {
            val phone = FakePhone(fields).apply { onServe = { "Done." } }
            val result = Pilot(phone, phone, { null }, { null }, { false }).run(words)
            assertEquals(words, Status.ASK, result.status)
            assertTrue(words, phone.served.isEmpty() && phone.did.isEmpty())
        }
    }

    @Test fun directionIsNotPartOfAFieldName() = runBlocking {
        val phone = FakePhone(fields)
        val result = Pilot(phone, phone, { null }, { null }, { false }).run("Set volume down to 40%")
        assertEquals(Line.Key.CLARIFY_VOLUME.english, result.english)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun leaveUnambiguousControlsAlone() = runBlocking {
        for ((words, rows) in listOf("Set brightness to 40%" to fields, "Set the phone volume to 40%" to fields,
            "Set volume to fifty percent" to emptyList())) {
            val phone = FakePhone(rows).apply { onServe = { "Done." } }
            val outcome = Pilot(phone, phone, { null }, { null }, { false }).run(words)
            assertEquals(words, Status.DONE, outcome.status)
            assertEquals(words, 1, phone.served.size)
        }
    }
}
