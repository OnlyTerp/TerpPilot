package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class N40DottedMeridiemAlarmTest {
    private fun alarm(time: String) = Move.Do(listOf(Step("do" to "alarm", "time" to time, "for" to "")))

    @Test fun dottedAmPmAlarmsWorkAcrossLanguages() {
        val cases = listOf(
            "Pon una alarma a las 7 p.m." to "19:00",
            "Pon una alarma a las 7 p.m" to "19:00",
            "Despiértame a las 7:30 a.m." to "07:30",
            "Pon una alarma a las 7:30 p. m." to "19:30",
            "Pon una alarma a las 12 a.m." to "00:00",
            "Pon una alarma a las 12 p.m." to "12:00",
            "Pon una alarma a las 12:30 p.m." to "12:30",
            "Wecker um 7:30 a.m." to "07:30",
            "Stell einen Wecker auf 7 Uhr p.m." to "19:00",
            "Mets un réveil à 7h30 p.m." to "19:30",
            "Réveil à 7 a.m." to "07:00",
            "Coloque um alarme para as 7:30 p.m." to "19:30",
            "Alarme às 7 a.m." to "07:00",
            "Imposta una sveglia alle 7:30 a.m." to "07:30",
            "Sveglia alle 7 p.m." to "19:00"
        )
        for ((phrase, time) in cases) {
            assertEquals(phrase, alarm(time), Reflexes.read(phrase, null, emptyList()))
        }
    }

    @Test fun ambiguousInvalidAndQuestionAlarmsStayRejected() {
        val rejected = listOf(
            "Wecker um 12 Uhr am morgen",
            "Despiértame a las doce de la mañana",
            "Pon una alarma a las 13 p.m.",
            "Pon una alarma a las 0 a.m.",
            "Pon una alarma a las 7:60 a.m.",
            "Pon una alarma a las 7 a m",
            "Pon una alarma a las 7 p.m. mañana",
            "Pon una alarma a las 7:30 p.m.?",
            "Pon una alarma a las 7 a..m."
        )
        for (phrase in rejected) {
            assertNull(phrase, Reflexes.read(phrase, null, emptyList()))
        }
    }
}
