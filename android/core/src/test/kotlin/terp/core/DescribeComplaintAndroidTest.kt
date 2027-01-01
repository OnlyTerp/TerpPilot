package terp.core

import org.junit.Assert.*
import org.junit.Test

class DescribeComplaintAndroidTest {
    private fun page(rows: List<Row> = listOf(Row(1, Kind.TEXT, "Inbox"))): Seen {
        val phone = FakePhone(rows, "Mail", "example.mail")
        return Seen.read(phone, phone.width, phone.height)
    }

    private fun status(line: String): String? {
        val before = page()
        return Describe.complaint(before, before.copy(rows = before.rows + Row(2, Kind.TEXT, line)))
    }

    @Test fun androidContractionSnackbarsTriggerComplaint() {
        for (line in listOf(
            "Can't send message",
            "Can't connect to server",
            "Can't load page",
            "Can’t load results"
        )) {
            assertEquals(line, status(line))
        }
    }

    @Test fun connectivityAndTimeoutBannersTriggerComplaint() {
        for (line in listOf(
            "No internet connection",
            "No network connection",
            "Something went wrong",
            "Request timed out",
            "Message not delivered",
            "You're offline",
            "You’re offline",
            "Device is offline",
            "Currently offline",
            "Connection lost",
            "Connection failed"
        )) {
            assertEquals(line, status(line))
        }
    }

    @Test fun benignOfflineAndCantWaitLabelsDoNotTriggerComplaint() {
        for (line in listOf(
            "Offline maps",
            "Available offline",
            "Download for offline",
            "Can't wait to see you",
            "Can’t wait to see you",
            "No errors"
        )) {
            assertNull(line, status(line))
        }
    }

    @Test fun preExistingErrorRowIsNotReReported() {
        val before = page(listOf(Row(1, Kind.TEXT, "Inbox"), Row(2, Kind.TEXT, "No internet connection")))
        val after = before.copy(rows = before.rows + Row(3, Kind.TEXT, "Updated just now"))
        assertNull(Describe.complaint(before, after))
    }

    @Test fun codeInsideContractionErrorIsStillVeiled() {
        val before = page(listOf(Row(1, Kind.TEXT, "Enter your one-time code 482913")))
        val now = before.copy(rows = before.rows + Row(2, Kind.TEXT, "Can't verify code 482913"))
        assertEquals("Can't verify code (hidden code)", Describe.complaint(before, now))

        val plain = page(listOf(Row(1, Kind.TEXT, "Sign in")))
        val standalone = plain.copy(rows = plain.rows + Row(2, Kind.TEXT, "Can't verify your verification code 482913"))
        assertEquals("Can't verify your verification code (hidden code)", Describe.complaint(plain, standalone))
    }
}
