package terp.core

import org.junit.Assert.*
import org.junit.Test

class CoordinateNumbersTest {
    private val pin = "Dropped pin 27.46980 153.02510"

    private fun press(app: String, pack: String) =
        Gate.risk(Step("do" to "click", "id" to 1), FakePhone(listOf(Row(1, Kind.ROW, pin)), app, pack), spoken = "open the pin")

    @Test fun `a pair of coordinates is no telephone number`() {
        for (place in listOf("-27.46980, 153.02510", "27.4698, 153.0251", pin, "(-27.4698, 153.0251)"))
            assertEquals(place, emptyList<String>(), Gate.numbers(place))
    }

    @Test fun `telephone numbers are still found`() {
        for (number in listOf("0412 555 010", "07 5555 0123", "1 800 555 0100", "412.555.0100"))
            assertEquals(listOf(number), Gate.numbers(number))
    }

    @Test fun `a telephone number after coordinates is still found`() {
        assertEquals(listOf("0412 555 010"), Gate.numbers("27.4698, 153.0251, call 0412 555 010"))
    }

    @Test fun `numbers beyond the limits or without a partner are no coordinates`() {
        assertEquals(listOf("153.0251"), Gate.numbers("95.4698, 153.0251"))
        assertEquals(listOf("190.0251"), Gate.numbers("27.4698, 190.0251"))
        assertEquals(listOf("153.0251"), Gate.numbers("153.0251"))
        // A country code makes it a telephone number.
        assertEquals(listOf("+27.4698 153.0251"), Gate.numbers("+27.4698 153.0251"))
    }

    @Test fun `a dropped pin in Maps does not ask about a call`() {
        assertNull(press("Maps", "com.google.android.apps.maps"))
    }

    @Test fun `the same row in a dialler still asks`() {
        val question = press("Phone", "com.google.android.dialer")
        assertTrue(question.toString(), question.orEmpty().contains("can start a call"))
    }
}
