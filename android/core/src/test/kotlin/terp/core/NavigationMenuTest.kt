package terp.core

import org.junit.Assert.*
import org.junit.Test

class NavigationMenuTest {
    private val button = Row(1, Kind.BUTTON, "Open navigation drawer")
    private val phone = FakePhone(listOf(button), "Mail", "example.mail")
    private val page = Seen.read(phone, phone.width, phone.height)
    private fun review(row: Row = button, screen: Seen = page.copy(rows = listOf(row)), act: String = "click") =
        Facts.read(Step("do" to act, "id" to row.id), screen, screen.row(row.id))!!

    @Test fun aNativeMenuCanBeReviewedByName() {
        for (name in listOf("Open navigation drawer", "Open navigation menu", "Main menu", "Navigation menu", "Open main menu")) {
            val result = review(button.copy(label = name))
            assertTrue(name, result.yes && Gate.knownPress(result))
            assertEquals(name, result.word)
            assertEquals(Asked.Deed.PRESS, result.deed)
        }
        assertTrue(review(button.copy(code = "navigation_button")).yes)
    }

    @Test fun neverInferAnEffectFromAnIconOrPosition() {
        for (other in listOf(button.copy(label = "Menu"), button.copy(label = "", code = "navigation_button"),
            button.copy(code = "delete_message"), button.copy(hint = "Send"), button.copy(value = "Share"),
            button.copy(enabled = false), button.copy(kind = Kind.ROW), button.copy(selected = true),
            button.copy(url = "https://example.org"), button.copy(web = true))) {
            assertFalse(other.toString(), review(other).yes)
        }
        for (act in listOf("hold", "point", "swipe")) assertFalse(act, review(act = act).yes)
    }

    @Test fun noMenusOnPartialOrAmbiguousScreens() {
        for (screen in listOf(page.copy(partial = true), page.copy(hidden = 1),
            page.copy(dialog = listOf("Confirm")), page.copy(url = "https://example.org"),
            page.copy(rows = listOf(button, button.copy(id = 2, label = "Main menu"))),
            page.copy(rows = listOf(button, Row(2, Kind.FIELD, "Password", secret = true))),
            page.copy(rows = listOf(button, Row(2, Kind.FIELD, "Subject", "Draft"))))) {
            assertFalse(review(screen = screen).yes)
        }
    }
}
