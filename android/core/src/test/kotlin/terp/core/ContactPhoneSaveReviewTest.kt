package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.SAVE
import terp.core.Asked.Deed.SEND

class ContactPhoneSaveReviewTest {
    private val packages = listOf("com.google.android.contacts", "com.samsung.android.app.contacts")
    private val spoken = "edit Lee"
    private val written = listOf(Gate.Typed("Phone number", "2025550112", "2025550111"))
    private val save = Step("do" to "click", "id" to 1)

    private fun editor(
        pack: String = packages.first(),
        vararg extra: Row,
        partial: Boolean = false,
    ) = FakePhone(
        listOf(
            Row(2, Kind.FIELD, "First name", "Lee"),
            Row(3, Kind.FIELD, "Phone number", "2025550112"),
            *extra,
            Row(1, Kind.BUTTON, "Save"),
        ),
        "Contacts",
        pack,
    ).apply { this.partial = partial }

    private fun read(phone: FakePhone, step: Step = save): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return requireNotNull(Facts.read(step, seen, seen.row(step.id)))
    }

    @Test fun `unrequested phone edit in Google and Samsung Contacts prompts and reviews as save`() {
        for (pack in packages) {
            val phone = editor(pack)
            assertNotNull(pack, Gate.riskPrompt(save, phone, spoken = spoken, written = written))
            val a = read(phone, save)
            assertEquals(pack, SAVE, a.deed)
            assertTrue(pack, a.yes)
        }
    }

    @Test fun `contact phone save review keeps empty recipients, preserves boxes, and shows number in prompt`() {
        for (pack in packages) {
            val phone = editor(pack)
            val a = read(phone, save)
            val prompt = requireNotNull(Gate.riskPrompt(save, phone, spoken = spoken, written = written))
            val q = prompt.checked(a).render(Line::toString)
            assertTrue(pack, a.to.isEmpty())
            assertEquals(
                pack,
                listOf(Gate.Typed("First name", "Lee"), Gate.Typed("Phone number", "2025550112")),
                a.boxes,
            )
            assertTrue(q, "2025550112" in q)
        }
    }

    @Test fun `separate To field or To line blocks save approval`() {
        for (pack in packages) {
            for (recipient in listOf(
                Row(4, Kind.FIELD, "To", "Jo"),
                Row(4, Kind.FIELD, "To", ""),
                Row(4, Kind.TEXT, "To: Jo"),
            )) {
                val a = read(editor(pack, recipient), save)
                assertFalse("$pack $recipient", a.yes)
            }
        }
    }

    @Test fun `duplicate phone fields or partial page blocks save approval`() {
        for (pack in packages) {
            for (otherPhone in listOf(
                Row(4, Kind.FIELD, "Phone number", "2025550113"),
                Row(4, Kind.FIELD, "Phone (Work)", "2025550113"),
            )) {
                val a = read(editor(pack, otherPhone), save)
                assertFalse("$pack $otherPhone", a.yes)
            }
            val twoNonLiteralPhones = FakePhone(
                listOf(
                    Row(2, Kind.FIELD, "First name", "Lee"),
                    Row(3, Kind.FIELD, "Phone (Mobile)", "2025550112"),
                    Row(4, Kind.FIELD, "Phone (Work)", "2025550113"),
                    Row(1, Kind.BUTTON, "Save"),
                ),
                "Contacts",
                pack,
            )
            assertFalse("$pack two non-literal phones", read(twoNonLiteralPhones, save).yes)
            assertFalse("$pack partial", read(editor(pack, partial = true), save).yes)
        }
    }

    @Test fun `send button beside phone number and message retains send deed and recipient number`() {
        val step = Step("do" to "click", "id" to 1)
        val messaging = FakePhone(
            listOf(
                Row(2, Kind.FIELD, "Phone number", "2025550112"),
                Row(3, Kind.FIELD, "Message", "Hello"),
                Row(1, Kind.BUTTON, "Send"),
            ),
            "Messages",
            "com.google.android.apps.messaging",
        )
        val a = read(messaging, step)
        assertEquals(SEND, a.deed)
        assertEquals("2025550112", a.to.single().number)

        val inContacts = FakePhone(
            listOf(
                Row(2, Kind.FIELD, "First name", "Lee"),
                Row(3, Kind.FIELD, "Phone number", "2025550112"),
                Row(4, Kind.FIELD, "Message", "Hello"),
                Row(1, Kind.BUTTON, "Send"),
            ),
            "Contacts",
            packages.first(),
        )
        val b = read(inContacts, step)
        assertEquals(SEND, b.deed)
        assertEquals("2025550112", b.to.single().number)
    }

    @Test fun `clean spoken press Save without written changes does not prompt`() {
        for (pack in packages) {
            val phone = editor(pack)
            assertNull(pack, Gate.risk(save, phone, spoken = "press Save"))
        }
    }
}
