package terp.core

import org.junit.Assert.*
import org.junit.Test

class OpenAppWithArticleTest {
    private fun apps(vararg names: String) = names.mapIndexed { i, name -> AppInfo(name, "example.app$i") }
    private fun opened(said: String, vararg names: String) =
        (Reflexes.read(said, null, apps(*names)) as? Move.Do)?.steps?.single()?.let { assertEquals("open", it.act); it.string("app") }

    @Test fun anAppCanBeNamedWithItsArticle() {
        for ((said, name) in listOf("Öffne die Kamera" to "Kamera", "Starte den Kalender" to "Kalender", "Mach die Uhr auf" to "Uhr", "Bitte den Kalender öffnen" to "Kalender",
            "Abre la cámara" to "Cámara", "Abre el calendario, por favor" to "Calendario", "Ouvre la calculatrice" to "Calculatrice", "Ouvre l’horloge" to "Horloge",
            "Ouvre les paramètres" to "Paramètres", "Abre a câmera" to "Câmera", "Abra o WhatsApp" to "WhatsApp", "Apri la fotocamera" to "Fotocamera", "Apri il calendario" to "Calendario")) {
            assertEquals(said, name, opened(said, name, "Maps"))
        }
    }

    @Test fun anInstalledNameWithAnArticleComesFirst() {
        assertEquals("Die Zeit", opened("Öffne die Zeit", "Die Zeit", "Zeit"))
        assertEquals("La Liga", opened("Abre La Liga", "La Liga", "Liga"))
        // Two of them: nobody can tell which, and the bare name is another app.
        assertNull(opened("Öffne die Zeit", "Die Zeit", "Die Zeit", "Zeit"))
    }

    @Test fun anythingElseIsLeftToTheBrain() {
        for (said in listOf("Öffne die Kamera nicht", "Öffne die Kamera und die Uhr", "Abre la cámara y Maps", "Ouvre la", "Öffne die Musik", "Öffne die die Kamera", "Não abra a câmera")) {
            assertNull(said, opened(said, "Kamera", "Uhr", "Cámara", "Câmera", "Maps"))
        }
        assertNull(opened("Öffne die Kamera", "Kamera", "Kamera"))
    }
}
