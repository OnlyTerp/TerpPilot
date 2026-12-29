package com.onlyterp.terppilot

import kotlinx.coroutines.*
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.first
import org.junit.Assert.*
import org.junit.Test
import org.w3c.dom.Element
import terp.core.*
import terp.core.Event.Hold.Action
import terp.core.Line.Key
import terp.core.View.Mode
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory

/** Proves resource completeness, argument parity across all 21 languages, English word-for-word parity,
 * full requests in German and Arabic, and identical model prompts in English and Japanese. */
/** What the person reads and hears is the same sentence as in the core, with the short forms people use. The model keeps the long ones. */
internal fun contracted(sentence: String) = listOf("could", "did", "do", "does", "is", "are", "was", "has", "have").fold(sentence) { text, word -> text.replace(Regex("\\b($word) not\\b", RegexOption.IGNORE_CASE)) { if (it.value.endsWith("Not")) it.value else it.groupValues[1] + "n’t" } }
    .replace("cannot", "can’t").replace("Cannot", "Can’t").replace("will not", "won’t").replace("I am ", "I’m ")

class SaysTest {
    private val resDir = listOf(File("src/main/res"), File("app/src/main/res")).first { it.isDirectory }
    private val placeholder = Regex("""%(?:[1-9]\$)?[sd%]""")
    private val otherLocales = listOf(
        "de", "es", "fr", "pt", "it", "nl", "sv", "da", "nb", "pl",
        "tr", "ru", "uk", "vi", "ja", "ko", "zh-rCN", "ar", "hi", "in",
    )
    private val pluralQuants = mapOf(
        "vi" to setOf("other"), "ja" to setOf("other"), "ko" to setOf("other"), "zh-rCN" to setOf("other"), "in" to setOf("other"),
        "es" to setOf("one", "many", "other"), "fr" to setOf("one", "many", "other"),
        "it" to setOf("one", "many", "other"), "pt" to setOf("one", "many", "other"),
        "pl" to setOf("one", "few", "many", "other"), "ru" to setOf("one", "few", "many", "other"),
        "uk" to setOf("one", "few", "many", "other"),
        "ar" to setOf("zero", "one", "two", "few", "many", "other"),
    )

    private data class ResBundle(val strings: Map<String, String>, val plurals: Map<String, Map<String, String>>)

    private fun parseXml(file: File): ResBundle {
        assertTrue("Missing ${file.path}", file.isFile)
        val doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file)
        val strings = linkedMapOf<String, String>()
        val plurals = linkedMapOf<String, Map<String, String>>()
        val nodes = doc.documentElement.childNodes
        for (i in 0 until nodes.length) {
            val n = nodes.item(i) as? Element ?: continue
            val name = n.getAttribute("name")
            when (n.tagName) {
                "string" -> strings[name] = unescapeAndroid(n.textContent)
                "plurals" -> {
                    val items = linkedMapOf<String, String>()
                    val children = n.childNodes
                    for (j in 0 until children.length) {
                        val item = children.item(j) as? Element ?: continue
                        if (item.tagName == "item") items[item.getAttribute("quantity")] = unescapeAndroid(item.textContent)
                    }
                    plurals[name] = items
                }
            }
        }
        return ResBundle(strings, plurals)
    }

    /** Matches Android AAPT string-resource unescaping (\n, \t, \', \", \\). */
    private fun unescapeAndroid(raw: String): String {
        val out = StringBuilder(raw.length)
        var i = 0
        while (i < raw.length) {
            val c = raw[i]
            if (c == '\\' && i + 1 < raw.length) {
                when (val next = raw[i + 1]) {
                    'n' -> out.append('\n')
                    't' -> out.append('\t')
                    '\'', '"', '\\' -> out.append(next)
                    else -> { out.append(c); out.append(next) }
                }
                i += 2
            } else {
                out.append(c)
                i++
            }
        }
        return out.toString()
    }

    private fun resourceName(key: Line.Template): String {
        val id = Says.resource(key)
        val cls = if (key.plural) R.plurals::class.java else R.string::class.java
        return cls.fields.firstOrNull { it.getInt(null) == id }?.name
            ?: error("Says.resource(${key.name}) did not resolve in ${cls.simpleName}")
    }

    private fun quantityFor(lang: String, count: Int): String = when (lang) {
        "ja", "ko", "vi", "zh-rCN", "in" -> "other"
        "ar" -> when {
            count == 0 -> "zero"
            count == 1 -> "one"
            count == 2 -> "two"
            count % 100 in 3..10 -> "few"
            count % 100 in 11..99 -> "many"
            else -> "other"
        }
        else -> if (count == 1) "one" else "other"
    }

    /** Formats a [Line] using the real `strings_core.xml` of [lang] ("" for English). */
    private fun xmlSays(lang: String): (Line) -> String {
        val folder = if (lang.isEmpty()) "values" else "values-$lang"
        val bundle = parseXml(File(resDir, "$folder/strings_core.xml"))
        fun render(line: Line): String {
            val name = resourceName(line.key)
            val args = line.args.map { if (it is Line) render(it) else it }.toTypedArray()
            val template = if (line.key.plural) {
                val count = args.first() as Int
                val q = quantityFor(lang, count)
                bundle.plurals[name]?.get(q) ?: bundle.plurals[name]?.getValue("other")!!
            } else bundle.strings.getValue(name)
            return if (args.isEmpty()) template else String.format(java.util.Locale.US, template, *args)
        }
        return ::render
    }

    private fun formatSignature(template: String) = placeholder.findAll(template).map { it.value }.sorted().toList()

    private fun sampleArgs(key: Key): List<List<Any>> = when (key) {
        Key.NOTES_LIMIT -> listOf(listOf(1), listOf(200))
        Key.GATE_REPLACE_CHARS -> listOf(listOf(1, "Notes", "Hi", "WhatsApp"), listOf(12, "Notes", "Hi", "WhatsApp"))
        else -> listOf(key.kinds.mapIndexed { i, kind -> if (kind == 'd') 55 + i else "Arg${i + 1}" })
    }

    @Test fun `every Key has a matching resource and English matches core word for word`() {
        val en = parseXml(File(resDir, "values/strings_core.xml"))
        val enSays = xmlSays("")
        val seenNames = mutableSetOf<String>()

        for (key in Key.entries) {
            val name = resourceName(key)
            assertTrue("Expected core_ prefix for ${key.name}: $name", name.startsWith("core_"))
            assertTrue("Duplicate resource $name for ${key.name}", seenNames.add(name))
            if (key.plural) {
                assertTrue("Missing plural $name", name in en.plurals)
                assertEquals("Unexpected plural quantities in English for $name", setOf("one", "other"), en.plurals[name]!!.keys)
            } else {
                assertTrue("Missing string $name", name in en.strings)
            }
            for (args in sampleArgs(key)) {
                val line = Line(key, args)
                assertEquals("English mismatch for ${key.name} ($args)", contracted(line.toString()), enSays(line))
            }
        }
        assertEquals("Extra or missing English entries", en.strings.size + en.plurals.size, Key.entries.size)
        // Nested Line check too
        val nested = Line(Key.GATE_PRESS, Line(Key.CONTROL_UNNAMED_MARKED, "Send"), Line(Key.PLACE_OWN))
        assertEquals(contracted(nested.toString()), enSays(nested))
    }

    @Test fun `all 20 translations have every Key with matching argument counts, kinds and plural categories`() {
        val en = parseXml(File(resDir, "values/strings_core.xml"))
        for (lang in otherLocales) {
            val loc = parseXml(File(resDir, "values-$lang/strings_core.xml"))
            assertEquals("String keys mismatch in $lang", en.strings.keys, loc.strings.keys)
            assertEquals("Plural keys mismatch in $lang", en.plurals.keys, loc.plurals.keys)
            for ((name, enText) in en.strings) {
                val locText = loc.strings.getValue(name)
                assertTrue("Blank string $lang/$name", locText.isNotBlank())
                assertEquals("Placeholder mismatch in $lang/$name", formatSignature(enText), formatSignature(locText))
            }
            val expectedQuants = pluralQuants[lang] ?: setOf("one", "other")
            for ((name, enForms) in en.plurals) {
                val locForms = loc.plurals.getValue(name)
                assertEquals("Plural quantities mismatch in $lang/$name", expectedQuants, locForms.keys)
                val enSig = formatSignature(enForms.getValue("other"))
                for ((q, text) in locForms) {
                    assertTrue("Blank plural $lang/$name[$q]", text.isNotBlank())
                    assertEquals("Plural placeholder mismatch in $lang/$name[$q]", enSig, formatSignature(text))
                }
            }
        }
    }

    private class FakePhone(
        override var rows: List<Row>,
        override var app: String = "WhatsApp",
        override var pack: String = "com.whatsapp",
    ) : Phone, Screen, Services {
        override var key = 1
        override var title = app
        override var url = ""
        override var isBrowser = false
        override var selection: String? = null
        override var partial = false
        override var closed: String? = null
        override var dialog: List<String>? = null
        override var locked = false
        override var width = 1080
        override var height = 1920
        var focus: Int? = null
        val did = mutableListOf<String>()
        var onPress: FakePhone.(Row) -> Unit = {}
        fun replace(r: Row) { rows = rows.map { if (it.id == r.id) r else it } }
        override fun current() = this.takeUnless { locked }
        override fun apps() = listOf(AppInfo(app, pack))
        override suspend fun open(app: String): Screen { this.app = app; key++; return this }
        override suspend fun go(url: String): Screen { this.url = url; return this }
        override fun read() {}
        override fun focused() = row(focus)
        override fun press(row: Row) { did += "press ${row.label}"; onPress(row) }
        override fun hold(row: Row) { did += "hold ${row.label}" }
        override fun set(row: Row, value: String, add: Boolean) {
            replace(row.copy(value = if (add) row.value + value else value))
            focus = row.id
        }
        override fun type(text: String) {}
        override fun key(key: PhoneKey) { did += "key ${key.word}" }
        override fun scroll(way: Way, row: Row?) {}
        override fun tap(x: Int, y: Int, long: Boolean) {}
        override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) {}
        override suspend fun picture(keep: Boolean): ByteArray? = null
        override fun facts() = ""
        override suspend fun serve(step: Step, screen: Screen?) = ""
    }

    private class StubBrain(vararg val replies: String) : Brain {
        override val name = "Stub"
        override val room = 9000
        override val near = false
        val prompts = mutableListOf<String>()
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            prompts += text
            return replies.getOrElse(prompts.lastIndex) { "" }.also(onText)
        }
    }

    private class PretendAudio : Ears, Voice {
        val spoken = Channel<String>(Channel.UNLIMITED)
        override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit) = ""
        override fun finish() {}
        override suspend fun speak(text: String) = spoken.send(text)
        override suspend fun ask(text: String): Boolean {
            spoken.send(text)
            return true
        }
        override fun hush() {}
    }

    private fun runFlow(
        lang: String,
        goal: String,
        sendLabel: String,
        draft: String,
        expectedAction: Action = Action.SEND,
    ): Triple<String, Outcome, List<String>> = runBlocking {
        val says = xmlSays(lang)
        val to = Row(1, Kind.TEXT, "Priya", code = "toolbar_title", box = Box(40, 100, 880, 180))
        val msg = Row(2, Kind.FIELD, "Message", "", box = Box(40, 800, 880, 900))
        val send = Row(3, Kind.BUTTON, sendLabel, box = Box(900, 800, 1060, 900))
        val phone = FakePhone(listOf(to, msg, send), "WhatsApp", "com.whatsapp")
        phone.onPress = { if (it.id == 3) phone.rows = listOf(to, Row(4, Kind.TEXT, "Sent")) }
        val brain = StubBrain(
            """{"do":"set","id":2,"value":"$draft"}{"do":"click","id":3}{"do":"done","expect":[{"shows":"Sent"}]}""",
        )
        val audio = PretendAudio()
        val store = MemoryStore()
        val settings = Settings(store).apply { all = all.copy(speaks = true, language = lang) }
        withTimeout(6000) {
            val session = Session(this, audio, audio, History(store) { 500_000L }, settings, { 500_000L }, says) { ask, emit ->
                Pilot(phone, phone, { brain }, { brain }, ask, emit, says = says)
            }
            try {
                session.say(goal)
                val asking = session.view.first { it.mode == Mode.ASKING }
                val question = asking.question!!
                assertEquals(expectedAction, asking.action)
                assertEquals(question, audio.spoken.receive())
                session.answer(question, true)
                val done = session.view.first { it.mode == Mode.DONE }.outcome!!
                val spokenResult = audio.spoken.receive()
                assertEquals(done.aloud, spokenResult)
                Triple(question, done, done.steps)
            } finally {
                session.stop()
            }
        }
    }

    @Test fun `full request in German from question to result`() {
        val (question, outcome, steps) = runFlow("de", "Schreib Priya Bin gleich da", "Senden", "Bin gleich da")
        assertTrue(question, question.startsWith("„Senden“ in WhatsApp drücken?"))
        assertTrue(question, "Priya" in question && "Bin gleich da" in question)
        assertEquals(Status.DONE, outcome.status)
        assertEquals("Senden gedrückt", outcome.say)
        assertEquals(listOf("Text in Message eingegeben", "Senden gedrückt"), steps)
    }

    @Test fun `full request in Arabic from question to result`() {
        val ar = xmlSays("ar")
        // Verify Android Arabic Accessibility name from facts.md
        assertEquals("تسهيل الاستخدام", ar(Line(Key.PAGE_ACCESSIBILITY)))

        val (question, outcome, steps) = runFlow("ar", "أرسل إلى Priya أنا في الطريق", "إرسال", "أنا في الطريق")
        assertTrue(question, question.contains("هل تريد الضغط على"))
        assertTrue(question, "WhatsApp" in question && "Priya" in question && "أنا في الطريق" in question)
        // Bidi isolates wrap embedded app/control names so RTL order stays readable
        assertTrue(question, "\u2068" in question && "\u2069" in question)
        assertEquals(Status.DONE, outcome.status)
        assertTrue(outcome.say, outcome.say.contains("تم الضغط على") && "إرسال" in outcome.say)
        assertEquals(2, steps.size)
        assertTrue(steps[0], steps[0].contains("تمت كتابة نص في"))
        assertTrue(steps[1], steps[1].contains("تم الضغط على"))
    }

    @Test fun `what a model receives is letter for letter identical in English and Japanese`() {
        fun runPair(lang: String): Pair<List<String>, List<String>> = runBlocking {
            val says = xmlSays(lang)
            val to = Row(1, Kind.TEXT, "Mia", code = "toolbar_title", box = Box(40, 100, 880, 180))
            val msg = Row(2, Kind.FIELD, "Message", "", box = Box(40, 800, 880, 900))
            val send = Row(3, Kind.BUTTON, "Send", box = Box(900, 800, 1060, 900))
            val phone = FakePhone(listOf(to, msg, send), "Messages", "example.messages")
            phone.onPress = { if (it.id == 3) phone.rows = listOf(to, Row(4, Kind.TEXT, "Sent")) }
            val brain = StubBrain(
                """{"do":"set","id":2,"value":"See you soon"}{"do":"click","id":999}""",
                """{"do":"click","id":3}{"do":"done","expect":[{"shows":"Sent"}]}""",
                """{"do":"answer","say":"Sent to Mia."}""",
            )
            val audio = PretendAudio()
            val store = MemoryStore()
            val settings = Settings(store).apply { all = all.copy(speaks = false, language = lang) }
            val shown = mutableListOf<String>()
            withTimeout(6000) {
                val session = Session(this, audio, audio, History(store) { 500_000L }, settings, { 500_000L }, says) { ask, emit ->
                    Pilot(phone, phone, { brain }, { brain }, ask, emit, says = says)
                }
                try {
                    session.say("Text Mia See you soon")
                    val q = session.view.first { it.mode == Mode.ASKING }.question!!
                    shown += q
                    session.answer(q, true)
                    val firstDone = session.view.first { it.mode == Mode.DONE }.outcome!!
                    shown += firstDone.say

                    session.say("What does the screen say?")
                    val secondDone = session.view.first { it.mode == Mode.DONE && it.outcome!!.say == "Sent to Mia." }.outcome!!
                    shown += secondDone.say
                } finally {
                    session.stop()
                }
            }
            brain.prompts.toList() to shown
        }

        val (enPrompts, enShown) = runPair("")
        val (jaPrompts, jaShown) = runPair("ja")

        assertEquals(3, enPrompts.size)
        assertEquals(enPrompts, jaPrompts)
        assertTrue(enShown[0].startsWith("Press “Send” in Messages?"))
        assertTrue(jaShown[0], jaShown[0].startsWith("Messages で 「Send」 を押しますか？"))
        assertEquals("Pressed Send", enShown[1])
        assertEquals("Send を押しました", jaShown[1])
        assertEquals("Sent to Mia.", jaShown[2])
    }

    /** "Say yes or no" is only true if that very word counts as a yes, and as a no. */
    @Test fun `the words we ask for are the words we understand`() {
        for (locale in otherLocales) {
            val strings = File(resDir, "values-$locale").listFiles { f -> f.extension == "xml" }!!.fold(emptyMap<String, String>()) { all, f -> all + parseXml(f).strings }
            val language = when (locale) { "zh-rCN" -> "zh"; "in" -> "id"; "nb" -> "no"; else -> locale }
            fun heard(name: String): Set<Boolean> {
                val text = strings.getValue(name)
                val quoted = Regex("[“„«‘\"](?:\\u00a0)?([^”“»’\"]+?)(?:\\u00a0)?[”“»’\"]").findAll(text).map { it.groupValues[1] }.toList()
                val words = text.split(Regex("[^\\p{L}\\p{M}’'-]+")).map { if (locale == "ar") it.removePrefix("ب") else it }.filter { it.isNotEmpty() }        // "with yes" is one word there
                return (quoted.ifEmpty { words.indices.flatMap { a -> (a + 1..minOf(words.size, a + 3)).map { b -> words.subList(a, b).joinToString(" ") } } }).mapNotNull { Trust.answer(it, language) }.toSet()
            }
            for (name in listOf("bubble_say", "core_need_yes_no")) assertEquals("$locale $name: ${strings[name]}", setOf(true, false), heard(name))
            assertTrue("$locale: ${strings["core_say_yes_last_page"]}", true in heard("core_say_yes_last_page"))
            assertTrue("$locale: ${strings["bubble_last"]}", true in heard("bubble_last"))
        }
    }
}
