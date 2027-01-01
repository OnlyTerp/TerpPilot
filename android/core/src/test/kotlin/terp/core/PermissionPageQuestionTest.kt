package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import terp.core.Asked.Deed.ALLOW
import terp.core.Asked.Part.WHAT
import terp.core.Event.Hold.Action

class PermissionPageQuestionTest {
    private fun page(
        vararg rows: Row,
        pack: String = "com.android.permissioncontroller",
        title: String = "Permissions",
        dialog: List<String>? = null,
    ) = FakePhone(rows.toList(), "Permissions", pack).also {
        it.title = title
        it.dialog = dialog
    }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun `full page question supplies says for explicit allow choice and preserves dialog precedence`() {
        val phone = page(
            Row(2, Kind.TEXT, "Allow Maps to use your location?"),
            Row(1, Kind.BUTTON, "Only this time"),
            Row(3, Kind.BUTTON, "Don't allow"),
        )
        val a = read(phone)
        assertEquals(ALLOW, a.deed)
        assertEquals(listOf("Allow Maps to use your location?"), a.says)
        assertTrue(a.yes)

        for (capability in listOf("camera", "microphone")) {
            val question = "Allow Maps to use your $capability?"
            val other = read(page(Row(2, Kind.TEXT, question), Row(1, Kind.BUTTON, "Only this time")))
            assertEquals(ALLOW, other.deed)
            assertEquals(listOf(question), other.says)
            assertTrue(other.yes)
        }

        val withDialog = page(
            Row(2, Kind.TEXT, "Allow Maps to use your location?"),
            Row(1, Kind.BUTTON, "Only this time"),
            dialog = listOf("Allow Maps to use your camera?", "Only this time"),
        )
        val dialogAsked = read(withDialog)
        assertEquals(listOf("Allow Maps to use your camera?"), dialogAsked.says)
        assertTrue(dialogAsked.yes)
    }

    @Test fun `google permission controller shows full page question once with allow action`() = runBlocking {
        val question = "Allow Maps to use your location?"
        val phone = page(
            Row(2, Kind.TEXT, question),
            Row(1, Kind.BUTTON, "While using the app"),
            pack = "com.google.android.permissioncontroller",
        )
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; false }).run("press while using the app")
        assertEquals(Status.DECLINED, result.status)
        val h = holds.single()
        val q = h.question
        assertTrue(q, question in q)
        assertEquals(q, 1, q.split(question).size - 1)
        assertEquals(Action.ALLOW, h.action)
        assertTrue(phone.did.isEmpty())

        val step = Step("do" to "click", "id" to 1)
        val risk = Gate.risk(step, phone)!!
        assertTrue(risk, question in risk)
        assertEquals(risk, 1, risk.split(question).size - 1)

        val dialogPhone = page(
            Row(1, Kind.BUTTON, "While using the app"),
            pack = "com.google.android.permissioncontroller",
            dialog = listOf(question),
        )
        val dialogPrompt = Gate.riskPrompt(step, dialogPhone)!!.checked(read(dialogPhone)).render(Line::toString)
        assertEquals(dialogPrompt, 1, dialogPrompt.split(question).size - 1)
    }

    @Test fun `incomplete secret editable toggle ok settings and unrelated evidence stay unknown`() {
        val cases = listOf(
            page(Row(2, Kind.TEXT, "Allow access?"), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.TEXT, "Allow Maps to use your location?", secret = true), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.TEXT, "Maps uses your location to show nearby places."), Row(1, Kind.BUTTON, "Only this time"), title = "Location permission"),
            page(Row(2, Kind.FIELD, "Allow Maps to use your location?"), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.AREA, "Question", "Allow Maps to use your location?"), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.CHECKBOX, "Allow Maps to use your location?", selected = false), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.TEXT, "Allow Maps to use your location?"), Row(1, Kind.RADIO, "While using the app", selected = false)),
            page(Row(2, Kind.TEXT, "Allow Maps to use your location?"), Row(1, Kind.BUTTON, "OK")),
            page(Row(2, Kind.TEXT, "Allow Maps to use your location?"), Row(1, Kind.BUTTON, "Only this time"), pack = "com.android.settings", title = "Location"),
            page(Row(2, Kind.TEXT, "Allow Maps to use your location?"), Row(1, Kind.BUTTON, "Only this time"), pack = "com.android.packageinstaller"),
            page(Row(2, Kind.TEXT, "Allow Maps to use your contacts?"), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.TEXT, "Allow   to use your location?"), Row(1, Kind.BUTTON, "Only this time")),
            page(Row(2, Kind.TEXT, "Allow Maps\nExtra to use your location?"), Row(1, Kind.BUTTON, "Only this time")),
        )
        for (phone in cases) {
            val a = read(phone)
            assertTrue("${phone.pack} ${phone.rows} -> $a", WHAT in a.unknown)
            assertFalse("${phone.pack} ${phone.rows} -> $a", a.yes)
        }
        val toggleTarget = read(page(Row(2, Kind.TEXT, "Allow Maps to use your location?"), Row(1, Kind.CHECKBOX, "Allow", selected = false)))
        assertTrue(toggleTarget.says.isEmpty())
    }

    @Test fun `two different capability questions produce a manual card`() = runBlocking {
        val phone = page(
            Row(2, Kind.TEXT, "Allow Maps to use your location?"),
            Row(3, Kind.TEXT, "Allow Maps to use your camera?"),
            Row(1, Kind.BUTTON, "Only this time"),
        )
        val a = read(phone)
        assertEquals(ALLOW, a.deed)
        assertTrue(a.says.isEmpty())
        assertTrue(WHAT in a.unknown)
        assertFalse(a.yes)

        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, { holds += it; true }).run("press only this time")
        assertEquals(Status.FAIL, result.status)
        assertFalse(holds.single().asked!!.yes)
        assertEquals(Action.NONE, holds.single().action)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun `denial has null risk and user veto still blocks positive choice`() {
        for (pack in listOf("com.android.permissioncontroller", "com.google.android.permissioncontroller")) {
            val phone = page(
                Row(2, Kind.TEXT, "Allow Maps to use your location?"),
                Row(1, Kind.BUTTON, "Only this time"),
                Row(3, Kind.BUTTON, "Don't allow"),
                pack = pack,
            )
            val step = Step("do" to "click", "id" to 1)
            val denyStep = Step("do" to "click", "id" to 3)
            assertNull(pack, Gate.risk(denyStep, phone))
            assertNotNull(pack, Gate.ruledOut(step, phone, "don't allow"))
        }
    }

    @Test fun `replacing location by camera on review asks again and leaves did empty after refusal`() = runBlocking {
        val phone = page(
            Row(2, Kind.TEXT, "Allow Maps to use your location?"),
            Row(1, Kind.BUTTON, "Only this time"),
        )
        val holds = mutableListOf<Event.Hold>()
        val result = Pilot(phone, phone, { null }, { null }, {
            holds += it
            if (holds.size == 1) {
                phone.replace(Row(2, Kind.TEXT, "Allow Maps to use your camera?"))
                true
            } else {
                false
            }
        }).run("press only this time")
        assertEquals(Status.DECLINED, result.status)
        assertEquals(2, holds.size)
        assertFalse(holds.first().again)
        assertTrue("location" in holds.first().question)
        assertTrue(holds.last().again)
        assertTrue("camera" in holds.last().question)
        assertTrue(phone.did.isEmpty())
    }
}
