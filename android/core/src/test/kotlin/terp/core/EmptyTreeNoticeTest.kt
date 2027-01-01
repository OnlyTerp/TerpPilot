package terp.core

import org.junit.Assert.*
import org.junit.Test

class EmptyTreeNoticeTest {
    private val emptyNotice = "No readable controls were exposed (a WebView, custom view, or permission dialog may be hidden from accessibility). Do not assume nothing is on screen."
    private val webNotice = "Web content exposed no readable controls. Use {\"do\":\"see\"} or ask the user if needed."

    @Test fun `empty rows with no dialog emits hidden controls notice`() {
        val phone = FakePhone(emptyList(), "Browser", "example.browser")
        val seen = Seen.read(phone, phone.width, phone.height)
        val listing = Describe.list(seen, "open settings", 5000)
        assertEquals("Screen \"Browser\" in \"Browser\"\n$emptyNotice", listing.text)
        assertTrue(listing.ids.isEmpty())

        val populated = Describe.list(seen.copy(rows = listOf(Row(1, Kind.BUTTON, "Home"))), "open settings", 5000).text
        assertNull(Describe.changes(populated, listing.text))
    }

    @Test fun `only blank OTHER rows emit hidden controls notice`() {
        val phone = FakePhone(listOf(Row(1, Kind.OTHER, ""), Row(2, Kind.OTHER, "   ", value = " ")), "Viewer", "example.viewer")
        val seen = Seen.read(phone, phone.width, phone.height)
        val text = Describe.list(seen, "", 5000).text
        assertTrue(text, emptyNotice in text)
        assertFalse(text, webNotice in text)
    }

    @Test fun `blank web OTHER row alongside native chrome emits WebView notice`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Back"), Row(2, Kind.OTHER, "", web = true)), "Browser", "example.browser")
        val seen = Seen.read(phone, phone.width, phone.height)
        val text = Describe.list(seen, "", 5000).text
        assertTrue(text, webNotice in text)
        assertFalse(text, emptyNotice in text)
        assertTrue(text, "[1] button \"Back\"" in text)
    }

    @Test fun `normal populated screen stays byte identical with no extra notice`() {
        val mail = FakePhone(listOf(Row(1, Kind.TEXT, "Inbox"), Row(2, Kind.BUTTON, "Compose")), "Mail", "example.mail")
        val mailListing = Describe.list(Seen.read(mail, mail.width, mail.height), "", 5000)
        assertEquals("Screen \"Mail\" in \"Mail\"\n[1] text \"Inbox\"\n[2] button \"Compose\"", mailListing.text)

        val browser = FakePhone(listOf(Row(1, Kind.BUTTON, "Back"), Row(2, Kind.LINK, "Articles", web = true)), "Browser", "example.browser")
        val browserListing = Describe.list(Seen.read(browser, browser.width, browser.height), "", 5000)
        assertEquals("Screen \"Browser\" in \"Browser\"\n[1] button \"Back\"\n[2] link \"Articles\"", browserListing.text)
    }

    @Test fun `hidden private notifications keep private notice without claiming empty or webview`() {
        val phone = FakePhone(emptyList(), "System UI", "com.android.systemui")
        val seen = Seen.read(phone, phone.width, phone.height).copy(hidden = 2)
        val text = Describe.list(seen, "", 5000).text
        assertTrue(text, "Notifications left out because they belong to private apps or don't say which app they are from: 2." in text)
        assertFalse(text, emptyNotice in text)
        assertFalse(text, webNotice in text)
    }

    @Test fun `secret password row is not reported as empty and leaks nothing`() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Password", "s3cr3t-pass", secret = true)), "Bank", "example.bank")
        val seen = Seen.read(phone, phone.width, phone.height)
        val text = Describe.list(seen, "", 5000).text
        assertTrue(text, "[1] field \"\" (password)" in text)
        assertFalse(text, emptyNotice in text)
        assertFalse(text, webNotice in text)
        assertFalse(text, "Password" in text || "s3cr3t-pass" in text)

        val webSecret = seen.copy(rows = listOf(Row(1, Kind.OTHER, "", secret = true, web = true)))
        val webSecretText = Describe.list(webSecret, "", 5000).text
        assertFalse(webSecretText, emptyNotice in webSecretText)
        assertFalse(webSecretText, webNotice in webSecretText)
    }
}
