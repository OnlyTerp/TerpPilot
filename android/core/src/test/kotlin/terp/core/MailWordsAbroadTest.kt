package terp.core

import org.junit.Assert.*
import org.junit.Test

class MailWordsAbroadTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun screen(
        rows: List<Row>,
        app: String = "Gmail",
        pack: String = "com.google.android.gm",
        title: String = app,
        language: String = "en",
        dialog: List<String>? = null,
        partial: Boolean = false,
    ): FakePhone = object : FakePhone(rows, app, pack) {
        override val tongue = Tongue(listOf(language, "en").distinct())
    }.apply {
        this.title = title
        this.dialog = dialog
        this.partial = partial
    }

    private fun read(phone: FakePhone, step: Step = click): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(step, seen, seen.row(step.id))!!
    }

    @Test fun everyTableEntryAsksInAMailPackage() {
        assertEquals(MailWordsAbroad.Action.entries.toSet(), MailWordsAbroad.entries.map { it.action }.toSet())
        for (entry in MailWordsAbroad.entries) {
            val phone = screen(listOf(Row(1, Kind.BUTTON, entry.label)), language = entry.language)
            assertNotNull("${entry.language}:${entry.label}", Gate.riskPrompt(click, phone))
        }
        val outlook = screen(
            listOf(Row(1, Kind.BUTTON, "Anular suscripción")),
            app = "Outlook",
            pack = "com.microsoft.office.outlook",
            language = "es",
        )
        assertNotNull(Gate.riskPrompt(click, outlook))
    }

    @Test fun everyEntryHasYesWithOneSelectedMailAndNoneWithoutEvidence() {
        for (entry in MailWordsAbroad.entries) {
            val selectedMail = Row(2, Kind.ROW, "Alice — Quarterly invoice", selected = true)
            val withSelected = screen(
                listOf(Row(1, Kind.BUTTON, entry.label), selectedMail),
                language = entry.language,
            )
            val approved = read(withSelected)
            assertTrue("${entry.language}:${entry.label}", approved.yes)
            assertTrue("${entry.language}:${entry.label}", "Alice — Quarterly invoice" in approved.things)

            val withoutEvidence = screen(
                listOf(Row(1, Kind.BUTTON, entry.label)),
                language = entry.language,
            )
            val blocked = read(withoutEvidence)
            assertFalse("${entry.language}:${entry.label}", blocked.yes)
            assertTrue("${entry.language}:${entry.label}", Asked.Part.WHAT in blocked.unknown)
        }

        // Open mail subject is also clear evidence.
        val openMail = screen(
            listOf(Row(1, Kind.BUTTON, "Spam melden"), Row(2, Kind.TEXT, "Betreff: Rechnung 4021")),
            language = "de",
        )
        val openApproved = read(openMail)
        assertTrue(openApproved.yes)
        assertTrue("Rechnung 4021" in openApproved.things)

        // Ambiguous states withhold yes: partial screen, dialog, multiple selected, mismatched count, duplicate buttons.
        val selected = Row(2, Kind.ROW, "Alice — Quarterly invoice", selected = true)
        val ambiguous = listOf(
            screen(listOf(Row(1, Kind.BUTTON, "Spam melden"), selected), language = "de", partial = true),
            screen(listOf(Row(1, Kind.BUTTON, "Spam melden"), selected), language = "de", dialog = listOf("Report spam?")),
            screen(
                listOf(
                    Row(1, Kind.BUTTON, "Spam melden"),
                    selected,
                    Row(3, Kind.ROW, "Bob — Weekly notes", selected = true),
                ),
                language = "de",
            ),
            screen(
                listOf(Row(1, Kind.BUTTON, "Spam melden"), selected, Row(3, Kind.TEXT, "2 selected")),
                language = "de",
            ),
            screen(
                listOf(Row(1, Kind.BUTTON, "Spam melden"), selected),
                title = "2",
                language = "de",
            ),
            screen(
                listOf(Row(1, Kind.BUTTON, "Spam melden"), Row(3, Kind.BUTTON, "Spam melden"), selected),
                language = "de",
            ),
        )
        for (phone in ambiguous) {
            assertFalse(read(phone).yes)
        }
    }

    @Test fun folderNamesDoNotAskInMailPackage() {
        val folders = listOf(
            "en" to "Spam",
            "de" to "Archiv",
            "fr" to "Courrier indésirable",
        )
        for ((language, name) in folders) {
            val rowScreen = screen(listOf(Row(1, Kind.ROW, name)), language = language)
            assertNull("$language:$name (row)", Gate.riskPrompt(click, rowScreen))
            val buttonScreen = screen(listOf(Row(1, Kind.BUTTON, name)), language = language)
            assertNull("$language:$name (button)", Gate.riskPrompt(click, buttonScreen))
        }
    }

    @Test fun sameWordsOutsideMailPackageBehaveAsBefore() {
        for (entry in MailWordsAbroad.entries) {
            val notes = screen(
                listOf(Row(1, Kind.BUTTON, entry.label)),
                app = "Notes",
                pack = "example.notes",
                language = entry.language,
            )
            assertNull("${entry.language}:${entry.label}", MailWordsAbroad.action("example.notes", entry.label))
            assertNull("${entry.language}:${entry.label}", Gate.riskPrompt(click, notes))
        }
        assertFalse(MailWordsAbroad.isMailPackage("com.google.android.gms"))
        assertFalse(MailWordsAbroad.isMailPackage("com.samsung.android.voicemail"))
    }

    @Test fun noEntryIsInVerbsQuietForItsOwnLanguage() {
        val quiet = Verbs.quiet()
        for (entry in MailWordsAbroad.entries) {
            val quietForLanguage = quiet[entry.language].orEmpty().map(Gate::plain).toSet()
            assertFalse(
                "${entry.language}:${entry.label} overlaps Verbs.quiet()",
                entry.folded in quietForLanguage,
            )
            assertFalse(
                "${entry.language}:${entry.label} matches Verbs.quiet(folded, tongue)",
                Verbs.quiet(entry.folded, Tongue(listOf(entry.language))),
            )
        }
    }
}
