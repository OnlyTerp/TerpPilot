package com.onlyterp.terppilot.services

import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Says
import com.onlyterp.terppilot.contracted
import java.io.File
import java.util.Locale
import javax.xml.parsers.DocumentBuilderFactory
import org.junit.Assert.*
import org.junit.Test
import org.w3c.dom.Element
import terp.core.Line
import terp.core.Services
import terp.core.Step
import terp.core.Trouble
import terp.core.Unsure

class PhoneTextTest {
    private val main = listOf(File("src/main"), File("app/src/main")).first { it.isDirectory }

    @Test fun `phone text keeps the sentences and argument order used by the model`() {
        val xml = File(main, "res/values/strings_phone.xml")
        val strings = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(xml).getElementsByTagName("string")
        val english = (0 until strings.length).associate {
            val entry = strings.item(it) as Element
            entry.getAttribute("name") to entry.textContent
        }
        assertEquals(PhoneText.entries.size, strings.length)
        for (key in PhoneText.entries) {
            val name = "phone_" + key.name.lowercase(Locale.ROOT)
            assertEquals(name, R.string::class.java.getField(name).getInt(null), Says.resource(key))
            assertEquals(name, contracted(key.english), english.getValue(name))
            val args: List<Any> = key.kinds.map { if (it == 'd') 42 else "Tom" }
            assertEquals(name, String.format(Locale.ROOT, key.english, *args.toTypedArray()), Line(key, args).toString())
        }
    }

    @Test fun `results and failures keep the original words when the display language changes`() {
        val reply = Services.Reply(Line(PhoneText.CHARGING, percent(57)))
        assertEquals("Battery is at 57%. It is charging.", reply.english)
        assertEquals("CHARGING", reply.shown { it.key.name })
        val alarm = Services.Reply(Line(PhoneText.NEXT_ALARM, Line.Time(java.time.LocalTime.of(7, 30))))
        assertEquals("The next alarm is at 07:30.", alarm.english)
        assertEquals("NEXT_ALARM", alarm.shown { it.key.name })
        assertEquals("Choose a timer from one second to 24 hours.", Line(PhoneText.TIMER_RANGE, integer(24)).toString())
        assertEquals("The timer is running: 1 hour, 5 minutes.", Line(PhoneText.TIMER_RUNNING, Line.Length(3900)).toString())
        assertEquals("The ringer is on.", Line(PhoneText.RING).toString())
        assertEquals("Do Not Disturb is off.", Line(PhoneText.DND_OFF).toString())
        assertEquals("Choose a level from 0 to 100.", Line(PhoneText.LEVEL_RANGE, 0, 100).toString())
        assertEquals("\"Tom\", \"Private entry\"", privateNames(listOf("Tom", null)).toString())
        val missing = assertThrows(Trouble::class.java) { Step("do" to "alarm").field("time") }
        assertEquals(PhoneText.FIELD_REQUIRED, missing.line?.key)
        assertEquals("I need a value for time.", missing.message)
        assertEquals("I could not check that switch.", Unsure(Line(PhoneText.SWITCH_UNSURE)).message)
    }

    @Test fun `phone failures use lines instead of English literals`() {
        val source = File(main, "kotlin/com/onlyterp/terppilot")
        val literal = Regex("""\b(?:Trouble|Down|Unsure|failed)\s*\(\s*(?:\w+\s*=\s*)?["]""")
        val sentence = Regex("""(?m)^\s*(?:(?:return|else|->)\s+|[^"\n]*=\s*)?"[A-Z][^"\n]* [^"\n]*[.!?]["]""")
        val failures = mutableListOf<String>()
        val files = source.walkTopDown().filter { it.extension == "kt" }.toList()
        assertTrue(files.isNotEmpty())
        for (file in files) {
            val text = file.readText()
            for (match in literal.findAll(text) + sentence.findAll(text)) {
                failures += file.name + ":" + (1 + text.take(match.range.first).count { it == '\n' })
            }
        }
        assertTrue(failures.joinToString(), failures.isEmpty())
    }
}
