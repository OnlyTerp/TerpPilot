package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class N20FoldedQuickRepliesTest {
    private class Phone(rows: List<Row>, pack: String, override val tongue: Tongue) : Screen by FakePhone(rows, "App", pack) {
        override var title = ""
        override var dialog: List<String>? = null
        override val url = ""
        override val isBrowser = false
        override val partial = false
        override val closed: String? = null
        override val selection: String? = null
        override fun focused(): Row? = null
        override fun whole(row: Row) = row.value
        override fun readAll() {}
    }

    private fun asks(label: String, pack: String, tongue: Tongue, rows: List<Row> = emptyList(), dialog: List<String>? = null): Boolean {
        val phone = Phone(listOf(Row(1, Kind.BUTTON, label)) + rows, pack, tongue)
        phone.dialog = dialog
        return Gate.risk(Step("do" to "click", "id" to 1), phone, spoken = "press it") != null
    }

    @Test fun `folded quick replies in Hindi Japanese and Thai still ask before sending`() {
        val hi = Tongue(listOf("hi-IN"), refuses = listOf("नहीं", "बाद में"))
        val ja = Tongue(listOf("ja-JP"), refuses = listOf("後で", "あとで"))
        val th = Tongue(listOf("th-TH"), refuses = listOf("ไม่"))
        val chatBox = listOf(Row(9, Kind.AREA, "Text message"))
        for ((label, tongue) in listOf(
            "नहीं" to hi,
            "बाद में" to hi,
            "後で" to ja,
            "あとで" to ja,
            "ไม่" to th
        )) {
            assertTrue("reply $label", Verbs.reply(Gate.plain(label)))
            assertTrue("systemui $label", asks(label, "com.android.systemui", tongue))
            assertTrue("messaging $label", asks(label, "com.google.android.apps.messaging", tongue, rows = chatBox))
            assertTrue("share $label", asks(label, "com.android.intentresolver", Tongue(tongue.languages, safe = listOf(label))))
            // In a phone system dialog, the same refusal word still declines without asking.
            assertFalse("dialog $label", asks(label, "com.android.systemui", tongue, dialog = listOf("Turn on Wi-Fi?")))
        }
    }
}
