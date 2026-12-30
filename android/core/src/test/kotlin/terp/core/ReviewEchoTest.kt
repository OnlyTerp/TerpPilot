package terp.core

import org.junit.Assert.*
import org.junit.Test

class ReviewEchoTest {
    @Test fun aReadingWithMissingOrAddedWordsCannotSupplyApproval() {
        val reading = Echo("Send the draft: Please do it tomorrow?")
        assertTrue(Trust.answer("yes do it", "en") == true)
        assertTrue(reading.matches("yes do it"))
        assertTrue(reading.matches("please do it"))
        assertTrue(Echo("Yes, Mia, please call.").matches("yes please"))
        assertTrue(Echo("请确认地址").matches("确认"))
        assertTrue(Echo("ไม่ใช่").matches("ใช่"))
        assertTrue(Echo("해 주세요").matches("해주세요"))
        assertTrue(Echo("해주세요").matches("해 주세요"))
    }

    @Test fun distinctRepliesAndRefusalsStillReachTheReview() {
        val reading = Echo("Send the draft: Please do it tomorrow?")
        assertFalse(reading.matches("yes"))
        assertFalse(reading.matches("yes please"))
        assertFalse(reading.matches("don't do it"))
        assertFalse(reading.matches("stop"))
        assertFalse(Echo("Yesterday's draft").matches("yes"))
    }
}
