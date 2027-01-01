package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PoliteShortAnswerTest {
    private fun talk() = FakePhone(listOf(Row(1, Kind.BUTTON, "Save"))).apply { onServe = { "Done." } }.let { phone ->
        phone to Pilot(phone, phone, { null }, { null }, { false })
    }

    @Test fun theTorchQuestionTakesAPoliteAnswer() = runBlocking {
        val on = listOf("On, please.", "On please", "Please, on", "Turn it on, please", "An bitte", "Bitte an!", "Encendida, por favor", "Allumée s’il te plaît",
            "Ligada, por favor", "Per favore, accesa", "Aan alsjeblieft", "På, tack", "Açık lütfen", "Включи, пожалуйста", "オン、お願いします")
        val off = listOf("Off, please", "Aus, bitte", "Apagada por favor", "Éteinte, s'il vous plaît", "Uit, alstublieft", "Av, takk")
        for ((words, act) in listOf(on to "flashlight on", off to "flashlight off")) for (word in words) {
            val (phone, pilot) = talk()
            val asked = pilot.run("torch")
            assertEquals(Status.ASK, asked.status)
            assertEquals(word, Status.DONE, pilot.run(word, listOf("user: torch", "assistant: ${asked.english}")).status)
            assertEquals(word, listOf(act), phone.served.map { it.string("act") })
        }
    }

    @Test fun aNumberBesideAButtonTakesAPoliteAnswer() {
        for (said in listOf("Nummer drei, bitte", "Bitte drei", "Número tres, por favor", "trois s'il te plaît", "tre, tack", "3, bitte")) {
            assertEquals(said, 3, Reflexes.pick(said, 9))
        }
        assertNull(Reflexes.pick("neun, bitte", 3))
    }

    @Test fun onlyThePleaseIsLeftOut() {
        for (said in listOf("please", "bitte", "tak", "on or off, please", "not on, please", "on the table please", "pleaseon")) assertNull(said, Answers.switched(said))
        assertEquals(true, Answers.switched("on"))
        assertEquals(false, Answers.switched("off."))
    }
}
