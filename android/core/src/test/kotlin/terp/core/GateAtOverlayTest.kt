package terp.core

import org.junit.Assert.assertEquals
import org.junit.Test

class GateAtOverlayTest {
    private fun tap(x: Int, y: Int) = Step("do" to "point", "x" to x, "y" to y)

    @Test fun tapOnPopupOverSmallerBackgroundButtonReturnsPopup() {
        val save = Row(1, Kind.BUTTON, "Save", box = Box(100, 100, 200, 200))
        val popup = Row(2, Kind.POPUP, "Menu", box = Box(0, 0, 1000, 1000))
        val screen = FakePhone(listOf(save, popup))
        assertEquals(popup, Gate.at(tap(150, 150), screen, 1000, 1000))
    }

    @Test fun tapOnButtonInsidePopupReturnsThatInnerButton() {
        val back = Row(1, Kind.BUTTON, "Back", box = Box(100, 100, 200, 200))
        val popup = Row(2, Kind.POPUP, "Actions", box = Box(0, 0, 1000, 1000))
        val delete = Row(3, Kind.BUTTON, "Delete", box = Box(100, 100, 220, 220))
        val screen = FakePhone(listOf(back, popup, delete))
        assertEquals(delete, Gate.at(tap(150, 150), screen, 1000, 1000))
    }

    @Test fun popupNotCoveringTapPointDoesNotAffectHit() {
        val save = Row(1, Kind.BUTTON, "Save", box = Box(100, 100, 200, 200))
        val sheet = Row(2, Kind.POPUP, "Sheet", box = Box(0, 500, 1000, 1000))
        val screen = FakePhone(listOf(save, sheet))
        assertEquals(save, Gate.at(tap(150, 150), screen, 1000, 1000))
    }

    @Test fun withoutPopupSmallestPressableStillWins() {
        val card = Row(1, Kind.ROW, "Message card", box = Box(0, 0, 1000, 400))
        val button = Row(2, Kind.BUTTON, "Reply", box = Box(100, 100, 200, 200))
        val label = Row(3, Kind.TEXT, "Reply", box = Box(120, 120, 180, 180))
        val screen = FakePhone(listOf(card, button, label))
        assertEquals(button, Gate.at(tap(150, 150), screen, 1000, 1000))
    }

    @Test fun secondStackedPopupWinsOverFirst() {
        val firstPopup = Row(1, Kind.POPUP, "Sheet", box = Box(0, 0, 1000, 1000))
        val firstButton = Row(2, Kind.BUTTON, "Cancel", box = Box(100, 100, 200, 200))
        val secondMenu = Row(3, Kind.MENU, "More", box = Box(0, 0, 900, 900))
        val stackedWithoutInner = FakePhone(listOf(firstPopup, firstButton, secondMenu))
        assertEquals(secondMenu, Gate.at(tap(150, 150), stackedWithoutInner, 1000, 1000))

        val secondButton = Row(4, Kind.BUTTON, "Delete", box = Box(100, 100, 220, 220))
        val stackedWithInner = FakePhone(listOf(firstPopup, firstButton, secondMenu, secondButton))
        assertEquals(secondButton, Gate.at(tap(150, 150), stackedWithInner, 1000, 1000))
    }
}
