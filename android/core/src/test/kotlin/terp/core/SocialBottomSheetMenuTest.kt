package terp.core

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class SocialBottomSheetMenuTest {
    private fun click(id: Int) = Step("do" to "click", "id" to id)

    @Test fun facebookPostMoreOptionsAllowsSavePostWhileGatingReportPost() {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "More options"),
                Row(2, Kind.ROW, "Save post"),
                Row(3, Kind.ROW, "Copy link"),
                Row(4, Kind.ROW, "Hide post"),
                Row(5, Kind.ROW, "Report post")
            ),
            app = "Facebook",
            pack = "com.facebook.katana"
        ).apply {
            dialog = listOf("More options", "Save post", "Copy link", "Hide post", "Report post")
        }

        assertNull(Gate.risk(click(2), phone))
        assertNull(Gate.risk(click(3), phone))
        assertNull(Gate.risk(click(4), phone))
        assertNotNull(Gate.risk(click(5), phone))
    }

    @Test fun marketplaceFilterSheetAllowsLocalPickupAndApplyWithResetButtonPresent() {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Filters"),
                Row(2, Kind.BUTTON, "Reset"),
                Row(3, Kind.CHECKBOX, "Local pickup", selected = false),
                Row(4, Kind.BUTTON, "Apply")
            ),
            app = "Facebook",
            pack = "com.facebook.katana"
        ).apply {
            dialog = listOf("Filters", "Reset", "Local pickup", "Apply")
        }

        assertNull(Gate.risk(click(3), phone))
        assertNull(Gate.risk(click(4), phone))
        assertNotNull(Gate.risk(click(2), phone))
    }

    @Test fun messengerOptionsSheetAllowsSearchInConversationWhileGatingBlock() {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Options"),
                Row(2, Kind.ROW, "Search in conversation"),
                Row(3, Kind.ROW, "Block"),
                Row(4, Kind.ROW, "Report")
            ),
            app = "Messenger",
            pack = "com.facebook.orca"
        ).apply {
            dialog = listOf("Options", "Search in conversation", "Block", "Report")
        }

        assertNull(Gate.risk(click(2), phone))
        assertNotNull(Gate.risk(click(3), phone))
        assertNotNull(Gate.risk(click(4), phone))
    }

    @Test fun confirmationDialogWithProseAndActionButtonStillGatesOkAndConfirm() {
        val okSheet = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Delete this post?"),
                Row(2, Kind.TEXT, "This cannot be undone."),
                Row(3, Kind.BUTTON, "Cancel"),
                Row(4, Kind.BUTTON, "OK")
            ),
            app = "Facebook",
            pack = "com.facebook.katana"
        ).apply {
            dialog = listOf("Delete this post?", "This cannot be undone.", "Cancel", "OK")
        }
        assertNotNull(Gate.risk(click(4), okSheet))
        assertNull(Gate.risk(click(3), okSheet))

        val continueSheet = FakePhone(
            listOf(
                Row(1, Kind.BUTTON, "Cancel"),
                Row(2, Kind.BUTTON, "Continue")
            ),
            app = "Facebook",
            pack = "com.facebook.katana"
        ).apply {
            dialog = listOf("Delete this post?", "This cannot be undone.", "Cancel", "OK")
        }
        assertNotNull(Gate.risk(click(2), continueSheet))
    }

    @Test fun dialogProseMatchingBothHeadingTextAndButtonRemainsGated() {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Delete"),
                Row(2, Kind.BUTTON, "Cancel"),
                Row(3, Kind.BUTTON, "Delete"),
                Row(4, Kind.BUTTON, "OK")
            ),
            app = "Facebook",
            pack = "com.facebook.katana"
        ).apply {
            dialog = listOf("Delete", "Cancel", "OK")
        }

        assertNotNull(Gate.risk(click(4), phone))
        assertNotNull(Gate.risk(click(3), phone))
        assertNull(Gate.risk(click(2), phone))
    }
}
