package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.DELETE
import terp.core.Asked.Part

class SocialModerationGateTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun screen(
        row: Row,
        app: String = "Messenger",
        pack: String = "com.facebook.orca",
        dialog: List<String>? = null,
    ): FakePhone = FakePhone(listOf(row), app, pack).also { it.dialog = dialog }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun unsendRestrictIgnoreMoveToSpamAndUnfollowRequireApproval() {
        val labels = listOf(
            "Unsend",
            "Unsend for everyone",
            "Unsend for you",
            "Restrict",
            "Restrict Alex",
            "Ignore messages",
            "Move to spam",
            "Unfollow",
            "Unfollow Tech News",
        )
        for (label in labels) {
            val phone = screen(Row(1, Kind.BUTTON, label), app = "Facebook", pack = "com.facebook.katana")
            assertNotNull("Gate should guard $label without a composer box", Gate.riskPrompt(click, phone))
        }

        for (code in listOf("unsend_button", "restrict_user", "unfollow_btn")) {
            val phone = screen(Row(1, Kind.BUTTON, "", code = code), app = "Facebook", pack = "com.facebook.katana")
            assertNotNull("Gate should guard code $code", Gate.riskPrompt(click, phone))
        }
    }

    @Test fun unsendForEveryoneMapsToForeverDeleteDeed() {
        val phone = screen(
            Row(1, Kind.BUTTON, "Unsend for everyone"),
            dialog = listOf("Who do you want to unsend this message for?", "Unsend for everyone", "Unsend for you", "Cancel"),
        )
        val asked = read(phone)
        assertEquals(DELETE, asked.deed)
        assertTrue(asked.forever)
        assertTrue(asked.yes)
        assertTrue(asked.says.any { "unsend" in it.lowercase() })

        // Without dialog or visible target, bare "Unsend for everyone" still forces manual review.
        val bare = read(screen(Row(1, Kind.BUTTON, "Unsend for everyone")))
        assertEquals(DELETE, bare.deed)
        assertEquals(setOf(Part.WHAT), bare.unknown)
        assertFalse(bare.yes)
    }

    @Test fun removeForYouAndRemoveForEveryoneMapToDelete() {
        val removeEveryone = read(
            screen(
                Row(1, Kind.BUTTON, "Remove for everyone"),
                dialog = listOf("Remove this message?", "Remove for everyone", "Remove for you"),
            )
        )
        assertEquals(DELETE, removeEveryone.deed)
        assertTrue(removeEveryone.forever)
        assertTrue(removeEveryone.yes)

        val removeYou = read(
            screen(
                Row(1, Kind.BUTTON, "Remove for you"),
                dialog = listOf("Remove this message?", "Remove for you"),
            )
        )
        assertEquals(DELETE, removeYou.deed)
        assertFalse(removeYou.forever)
        assertTrue(removeYou.yes)

        val removeMsg = read(screen(Row(1, Kind.BUTTON, "Remove message")))
        assertEquals(DELETE, removeMsg.deed)
        assertEquals(listOf("message"), removeMsg.things)
        assertTrue(removeMsg.yes)
    }

    @Test fun dontDeleteRefusalBlocksUnsend() {
        for (label in listOf("Unsend", "Unsend for everyone", "Unsend for you")) {
            val phone = screen(Row(1, Kind.BUTTON, label))
            assertEquals(
                label,
                Line.Key.RULED_OUT_DELETE,
                Gate.ruledOutLine(click, phone, "Open Alex's chat, don't delete anything")?.key,
            )
        }
    }

    @Test fun harmlessFollowAndRestrictedSettingsBehaviorStaysIntact() {
        // Bare "Follow" stays non-blocking (GateTest invariant).
        assertNull(Gate.riskPrompt(click, screen(Row(1, Kind.BUTTON, "Follow"), app = "Facebook", pack = "com.facebook.katana")))
        // "Restricted settings" checkbox remains guarded by Gate.guards, not falsely matched by "restrict" label.
        assertFalse(Gate.label("Restricted settings"))
        assertNotNull(
            Gate.riskPrompt(
                click,
                screen(Row(1, Kind.CHECKBOX, "Restricted settings", selected = false), app = "Settings", pack = "com.android.settings"),
            )
        )
    }
}
