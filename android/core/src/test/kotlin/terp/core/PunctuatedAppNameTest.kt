package terp.core

import org.junit.Assert.*
import org.junit.Test

class PunctuatedAppNameTest {
    private val apps = listOf("e-Boks", "Disney+", "X-plore", "H&M", "AT&T Fiber", "YouTube", "Notes & Maps").mapIndexed { i, name -> AppInfo(name, "example.app$i") }
    private fun opened(said: String) = (Reflexes.read(said, null, apps) as? Move.Do)?.steps?.single()?.let { assertEquals("open", it.act); it.string("app") }

    @Test fun anAppWithAHyphenOrPlusInItsNameOpens() {
        for ((said, name) in listOf("Åbn e-Boks" to "e-Boks", "Åbn Disney+" to "Disney+", "Åpne Disney+" to "Disney+", "Öppna e-Boks" to "e-Boks", "Open X-plore even" to "X-plore",
            "Doe Disney+ open" to "Disney+", "Otwórz Disney+" to "Disney+", "Disney+'ı aç" to "Disney+", "Открой Disney+" to "Disney+", "Відкрий X-plore" to "X-plore",
            "Disney+を開いて" to "Disney+", "Disney+ 열어줘" to "Disney+", "打开Disney+" to "Disney+", "افتح Disney+" to "Disney+", "Disney+ खोलो" to "Disney+",
            "Buka Disney+" to "Disney+", "Mở Disney+" to "Disney+", "Åbn H&M" to "H&M", "Åbn AT&T Fiber" to "AT&T Fiber")) {
            assertEquals(said, name, opened(said))
        }
    }

    @Test fun sumsAndUnclearRequestsStayWhatTheyWere() {
        assertEquals(Move.Tell("7"), Reflexes.read("tre + fire", null, apps))
        assertEquals(Move.Tell("42"), Reflexes.read("femti - 8", null, apps))
        assertEquals(Move.Tell("7"), Reflexes.read("三 + 四", null, apps))
        for (said in listOf("Åbn Disney + YouTube", "Åbn Disney-", "Åbn YouTube &", "Åbn e-Boks og YouTube", "Åbn ikke e-Boks", "Åbn e-Mail", "tre + YouTube")) assertNull(said, opened(said))
    }
}
