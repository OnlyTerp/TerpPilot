package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PortugueseVolumeTest {
    @Test fun `formal volume commands need a destination level`() {
        val expected = Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to 35)))
        for (verb in listOf("Aumente", "Abaixe", "Diminua")) {
            val command = "$verb o volume"
            for (target in listOf("para 35%", "pra trinta e cinco por cento")) {
                val text = "$command $target"
                assertEquals(text, expected, Reflexes.read(text, null, emptyList()))
            }
            for (amount in listOf("em 35%", "35%", "para -35%", "para 101%", "para 35% ou 50%")) {
                val text = "$command $amount"
                assertNull(text, Reflexes.read(text, null, emptyList()))
            }
        }
        assertNull(Reflexes.read("Não aumente o volume para 35%", null, emptyList()))
    }
}
