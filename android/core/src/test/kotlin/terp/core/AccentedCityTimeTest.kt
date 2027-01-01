package terp.core

import org.junit.Assert.*
import org.junit.Test
import java.time.ZonedDateTime

class AccentedCityTimeTest {
    private val now = ZonedDateTime.parse("2026-01-20T12:00:00Z")

    @Test fun aCityMayBeWrittenWithItsAccents() {
        for ((said, answer) in listOf(
            "what time is it in bogotá" to "It is 07:00 in Bogotá.",
            "what's the time in zürich" to "It is 13:00 in Zürich.",
            "what's montréal's local time" to "It is 07:00 in Montréal.",
            "time in reykjavík" to "It is 12:00 in Reykjavík.",
            "what time is it in bogota\u0301" to "It is 07:00 in Bogotá.",
            "what time is it in são paulo" to "It is 09:00 in São Paulo.",
            "what date is it in zürich" to "Tuesday, 20 January 2026 in Zürich.",
        )) assertEquals(said, answer, ReflexWorldTime.read(said, now)?.words)
        assertEquals("It is 07:00 in Montréal.", ReflexWorldTime.reply("What time is it in Canada?", "Montréal", now)?.words)
    }

    @Test fun theSameQuestionInOtherLanguagesNeedsNoModel() {
        for ((said, city) in listOf("¿Qué hora es en Bogotá?" to "Bogotá", "Quelle heure est-il à Montréal ?" to "Montréal", "Que horas são em São Paulo?" to "São Paulo")) {
            val words = (Reflexes.read(said, null, emptyList()) as? Move.Tell)?.words.orEmpty()
            assertTrue("$said: $words", words.contains("in $city"))
        }
    }

    @Test fun aCountryWithSeveralClocksStillNeedsACity() {
        assertEquals(Move.Tell(Line(Line.Key.WHICH_CITY)), ReflexWorldTime.read("what time is it in méxico", now))
        for (place in listOf("málaga", "łódź", "ñandú")) assertNull(place, ReflexWorldTime.read("what time is it in $place", now))
    }
}
