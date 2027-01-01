package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexAmountsNightTest {
    private fun expectAlarm(phrase: String, time: String) {
        val expected = Move.Do(listOf(Step("do" to "alarm", "time" to time, "for" to "")))
        assertEquals(phrase, expected, ReflexAmounts.read(phrase))
    }

    @Test fun `Spanish de la noche sets an evening alarm`() {
        expectAlarm("pon una alarma a las 8 de la noche", "20:00")
    }

    @Test fun `Spanish de la noche preserves minutes`() {
        expectAlarm("alarma a las 9:30 de la noche", "21:30")
    }

    @Test fun `Portuguese da noite sets an evening alarm`() {
        expectAlarm("coloca um alarme para 8 da noite", "20:00")
    }

    @Test fun `Portuguese à noite sets an evening alarm`() {
        expectAlarm("alarme para às 10 à noite", "22:00")
    }

    @Test fun `twelve at night remains ambiguous`() {
        assertNull(ReflexAmounts.read("pon una alarma a las 12 de la noche"))
        assertNull(ReflexAmounts.read("coloca um alarme para 12 da noite"))
        assertNull(ReflexAmounts.read("alarme para às 12 à noite"))
    }

    @Test fun `German French and Italian evening alarms still work`() {
        expectAlarm("wecker um 8 uhr abends", "20:00")
        expectAlarm("réveil à 8 heures du soir", "20:00")
        expectAlarm("sveglia alle 8 di sera", "20:00")
    }
}
