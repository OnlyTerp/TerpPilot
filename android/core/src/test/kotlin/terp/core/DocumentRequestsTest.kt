package terp.core

import java.io.File
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class DocumentRequestsTest {
    private val manual = File("../docs/MANUAL.md").readText()
    private fun quotes(text: String) = Regex("“([^”]+)”").findAll(text).map { it.groupValues[1] }.toList()
    private val screen = FakePhone(listOf(Row(1, Kind.BUTTON, "Settings"), Row(2, Kind.FIELD, "Name"),
        Row(3, Kind.CHECKBOX, "Dark mode", selected = false)))
    private val apps = listOf(AppInfo("Maps", "com.google.android.apps.maps"))
    private fun read(words: String) = Reflexes.read(words, screen, apps)

    @Test fun shortRequests() = runBlocking {
        val section = manual.substringAfter("## Short requests").substringBefore("## Forms")
        val rows = section.lines().filter { it.startsWith("| “") }
        val calculators = listOf(AppInfo("Calculator", "com.sec.android.app.popupcalculator"),
            AppInfo("Calculator", "com.google.android.calculator"))
        val files = FakePhone(listOf(Row(1, Kind.BUTTON, "Show roots"),
            Row(2, Kind.TEXT, "Files in Downloads", code = "header_title"),
            Row(3, Kind.TEXT, "Downloads")), "Files", "com.android.documentsui")
        val actions = rows.flatMap { quotes(it.split('|')[1]) }.map { words ->
            when {
                words == "Open Downloads" -> {
                    val pilot = Pilot(files, files, { null }, { null }, { false })
                    assertEquals(Status.DONE, pilot.run(words).status)
                    "folder"
                }
                Reflexes.pick(words, 3) == 3 -> "third"
                Shade.answer(words, screen, null)?.localOnly == true -> "shade"
                else -> when (val move = read(words)) {
                    is Move.Do -> with(move.steps.single()) { string("act") ?: string("kind") ?: act }
                    is Move.Tell -> "answer"
                    Move.Numbers -> "numbers"
                    Move.Undo -> "undo"
                    else -> error("No short request for $words")
                }
            }
        }
        assertEquals(listOf("answer", "answer", "answer", "key", "scroll", "key", "click", "numbers", "third",
            "open", "folder", "go", "timer", "alarm", "volume", "mute", "silent", "flashlight on", "battery",
            "brightness", "play", "pause", "next", "go", "navigate", "shade", "shade", "settings", "settings",
            "photo", "video", "undo"), actions)
        val replies = quotes(rows.single { "Samsung" in it }.split('|')[2])
        assertEquals(2, replies.size)
        for (reply in replies) {
            val target = (Reflexes.chosen(reply, calculators, calculators) as Move.Do).steps.single().string("app")
            assertEquals(calculators.first(), Words.app(requireNotNull(target), calculators))
        }
        val (combined, screenshot) = quotes(section.substringAfterLast('|'))
        assertEquals(listOf("battery", "open"), Reflexes.split(combined, apps).map {
            (read(it) as Move.Do).steps.single().let { step -> step.string("act") ?: step.act }
        })
        assertEquals("screenshot", (read(screenshot) as Move.Do).steps.single().string("act"))
        val privacy = File("../docs/PRIVACY.md").readText()
        val picture = quotes(privacy.substringAfter("## Pictures of the screen").substringBefore("## Your voice")).single()
        assertEquals(read(screenshot), read(picture))
        val notification = quotes(privacy.substringAfter("## Spoken answers").substringBefore("## Other apps")).single()
        assertTrue(Shade.answer(notification, screen, null)?.localOnly == true)
    }

    @Test fun formsAndSetup() {
        val forms = manual.substringAfter("## Forms and other apps").substringBefore("## Routines")
        val bold = Regex("\\*\\*(.+?)\\*\\*")
        val steps = (quotes(forms.replace(bold, "")) + bold.findAll(forms).map { it.groupValues[1] })
            .map { (read(it) as Move.Do).steps.single() }
        assertEquals(listOf("dial", "app", "click", "message", "set"), steps.map { it.act })
        assertEquals("contact", steps[1].string("kind"))
        assertEquals("On my way", steps[3].string("text"))
        assertEquals("Priya", steps[4].string("value"))
        val sum = quotes(File("../README.md").readText().substringAfter("## Try it").substringBefore("## What leaves")).single()
        assertEquals("391", (read(sum) as Move.Tell).words)
        val controls = manual.substringAfter("While a request runs").substringBefore('\n')
        assertEquals(listOf(Later.Kind.STOP, Later.Kind.WAIT, Later.Kind.GO_ON), quotes(controls).map { Later.kind(it) })
        val privateApp = quotes(manual.substringAfter("## Private apps\n").substringBefore("## ")).single()
        assertNull(privateApp, read(privateApp))
        val (fact, play, correction) = quotes(manual.substringAfter("## Notes\n").substringBefore("## "))
        assertEquals("I park on level 3", MemoryRequests.read(fact, null) { apps }?.step?.string("note"))
        assertEquals("My patio speaker is called Den", MemoryRequests.read(correction, play) { apps }?.step?.string("note"))
        val routine = quotes(manual.substringAfter("## Routines\n").substringBefore("## ")).first()
        assertEquals(listOf("open Calendar", "open Maps"),
            MemoryRequests.read(routine, null) { apps + AppInfo("Calendar", "example.calendar") }?.step?.strings("goals"))
    }
}
