package terp.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class N20VietnameseHiddenFormatOrderTest {
    private class Phone(rows: List<Row>, override val tongue: Tongue) : Screen by FakePhone(rows, "App", "example.app") {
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

    private fun asks(label: String, tongue: Tongue = Tongue(listOf("vi-VN"))): Boolean {
        val phone = Phone(listOf(Row(1, Kind.BUTTON, label)), tongue)
        return Gate.risk(Step("do" to "click", "id" to 1), phone, spoken = "press it") != null
    }

    @Test fun `invisible format characters cannot bypass Vietnamese risky buttons`() {
        for (label in listOf(
            "B\u00ADán",
            "B\u200Bán",
            "B\u200Ba\u0301n",
            "Thanh to\u00ADán ngay",
            "Thanh to\u200Bán ngay",
            "Chuy\u00ADển khoản ngay",
            "Đăng x\u200Buất",
            "X\u200Bóa",
            "\uFF22án"
        )) {
            assertTrue(label, asks(label))
        }
        // Multi-word Vietnamese payment/transfer labels still ask on an English phone.
        for (label in listOf("Thanh to\u00ADán ngay", "Chuy\u00ADển khoản ngay")) {
            assertTrue("en $label", asks(label, Tongue.ENGLISH))
        }
    }

    @Test fun `harmless Vietnamese words stay quick even with format characters`() {
        for (label in listOf("Bạn", "B\u200Bạn", "Ba\u0323n", "Bạn bè", "Ban đêm")) {
            assertFalse(label, asks(label))
        }
    }
}
