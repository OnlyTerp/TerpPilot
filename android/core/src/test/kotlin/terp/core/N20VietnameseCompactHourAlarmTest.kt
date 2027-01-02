package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class N20VietnameseCompactHourAlarmTest {
    private fun alarm(time: String) = Move.Do(listOf(Step("do" to "alarm", "time" to time, "for" to "")))
    private fun read(phrase: String) = Reflexes.read(phrase, null, emptyList())

    @Test fun `compact h suffix before Vietnamese morning and afternoon periods`() {
        for (phrase in listOf(
            "Đặt báo thức lúc 7h sáng",
            "Đặt báo thức lúc 7h buổi sáng",
            "Đặt báo thức lúc 7 h sáng",
            "Đặt báo thức lúc 7 giờ sáng",
            "Gọi tôi dậy lúc 7h sáng"
        )) {
            assertEquals(phrase, alarm("07:00"), read(phrase))
        }
        for (phrase in listOf(
            "Đặt báo thức lúc 3h chiều",
            "Đặt báo thức lúc 3h buổi chiều",
            "Đặt báo thức lúc 3 giờ chiều",
            "Đánh thức tôi dậy lúc 3h chiều"
        )) {
            assertEquals(phrase, alarm("15:00"), read(phrase))
        }
    }

    @Test fun `ambiguous twelve and compound requests stay rejected`() {
        for (phrase in listOf(
            "Đặt báo thức lúc 12h sáng",
            "Đặt báo thức lúc 12h chiều",
            "Đặt báo thức lúc 7h",
            "Đặt báo thức lúc 7h sáng và mở Maps"
        )) {
            assertNull(phrase, read(phrase))
        }
    }
}
