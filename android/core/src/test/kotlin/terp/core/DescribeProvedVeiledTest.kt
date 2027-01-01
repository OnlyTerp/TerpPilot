package terp.core

import org.junit.Assert.*
import org.junit.Test

class DescribeProvedVeiledTest {
    private fun page(
        rows: List<Row>,
        app: String = "Notes",
        pack: String = "example.notes",
        title: String = app,
    ): Seen {
        val phone = FakePhone(rows, app, pack).apply { this.title = title }
        return Seen.read(phone, phone.width, phone.height)
    }

    @Test fun verificationCodeCannotBeProbedWithShowsOrValueChecks() {
        val before = page(
            rows = listOf(
                Row(1, Kind.TEXT, "Messages"),
                Row(2, Kind.FIELD, "Code", "")
            )
        )
        val after = before.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Your verification code is 482913"),
                Row(2, Kind.FIELD, "Code", "482913")
            )
        )
        assertFalse(Describe.proved(listOf(Step("shows" to "482913")), before, after))
        assertFalse(Describe.proved(listOf(Step("id" to 2, "value" to "482913")), before, after))

        val rotated = after.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Your verification code is 739201"),
                Row(2, Kind.FIELD, "Code", "739201")
            )
        )
        assertFalse(Describe.proved(listOf(Step("changed" to 0)), after, rotated))
        assertFalse(Describe.proved(listOf(Step("changed" to 2)), after, rotated))
    }

    @Test fun veiledPlaceholderMatchesWhatListShowed() {
        val before = page(rows = listOf(Row(1, Kind.TEXT, "Messages")))
        val after = before.copy(rows = listOf(Row(1, Kind.TEXT, "Your verification code is 482913")))
        val listed = Describe.list(after, "", 5000).text
        assertTrue(listed, "(hidden code)" in listed)
        assertFalse(listed, "482913" in listed)
        assertTrue(Describe.proved(listOf(Step("shows" to "(hidden code)")), before, after))
        assertFalse(Describe.proved(listOf(Step("shows" to "(hidden code)")), after, after))
    }

    @Test fun newScreenTitleProvesShowsCheck() {
        val before = page(
            app = "Settings",
            pack = "com.android.settings",
            title = "Settings",
            rows = listOf(Row(1, Kind.ROW, "Network"), Row(2, Kind.ROW, "Battery"))
        )
        val after = before.copy(
            title = "Display",
            rows = listOf(Row(1, Kind.ROW, "Brightness"), Row(2, Kind.ROW, "Dark theme"))
        )
        assertTrue(Describe.proved(listOf(Step("shows" to "Display")), before, after))
        assertTrue(Describe.proved(listOf(Step("shows" to "Display")), before, after.copy(key = before.key + 1)))

        val codeTitle = before.copy(title = "Sign-in code 482913")
        assertFalse(Describe.proved(listOf(Step("shows" to "482913")), before, codeTitle))
        assertTrue(Describe.proved(listOf(Step("shows" to "(hidden code)")), before, codeTitle))
    }

    @Test fun unchangedTitleCannotSelfProve() {
        val before = page(
            app = "Settings",
            pack = "com.android.settings",
            title = "Display",
            rows = listOf(Row(1, Kind.ROW, "Brightness"))
        )
        val after = before.copy(
            rows = listOf(Row(1, Kind.ROW, "Brightness"), Row(2, Kind.ROW, "Screen timeout"))
        )
        assertFalse(Describe.proved(listOf(Step("shows" to "Display")), before, before))
        assertFalse(Describe.proved(listOf(Step("shows" to "Display")), before, after))
    }

    @Test fun dialogLineProvesShowsCheckAndMasksCodes() {
        val before = page(
            app = "Mail",
            pack = "example.mail",
            title = "Inbox",
            rows = listOf(Row(1, Kind.TEXT, "Hello"))
        )
        val archived = before.copy(dialog = listOf("Archived 1 item"))
        assertTrue(Describe.proved(listOf(Step("shows" to "Archived")), before, archived))
        assertFalse(Describe.proved(listOf(Step("shows" to "Archived")), archived, archived))

        val verificationDialog = before.copy(dialog = listOf("Verification code 482913"))
        assertFalse(Describe.proved(listOf(Step("shows" to "482913")), before, verificationDialog))
        assertTrue(Describe.proved(listOf(Step("shows" to "(hidden code)")), before, verificationDialog))

        val withCodeOnPage = before.copy(rows = listOf(Row(1, Kind.TEXT, "Your verification code is 482913")))
        val repeatedInDialog = withCodeOnPage.copy(dialog = listOf("Code 482913"))
        assertFalse(Describe.proved(listOf(Step("shows" to "482913")), before, repeatedInDialog))
        assertFalse(Describe.proved(listOf(Step("shows" to "482913")), withCodeOnPage, repeatedInDialog))
    }
}
