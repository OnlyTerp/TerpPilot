package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed
import terp.core.Asked.Part

class FacebookStoryAndShareNowTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun screen(
        vararg rows: Row,
        app: String = "Facebook",
        pack: String = "com.facebook.katana",
        title: String = app,
        dialog: List<String>? = null,
    ) = FakePhone(rows.toList(), app, pack).also {
        it.title = title
        it.dialog = dialog
    }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun addToStoryAndAddToYourStoryRequireApproval() {
        for ((app, pack) in listOf("Facebook" to "com.facebook.katana", "Instagram" to "com.instagram.android")) {
            for (label in listOf("Add to story", "Add to your story", "Add to my story", "Post to story", "Share to story", "Share to your story")) {
                val phone = screen(
                    Row(2, Kind.IMAGE, "Sunset beach photo"),
                    Row(1, Kind.BUTTON, label),
                    app = app,
                    pack = pack,
                    title = "Story",
                )
                assertTrue(label, Gate.label(label))
                assertNotNull("$app / $label", Gate.risk(click, phone))
            }
        }
    }

    @Test fun createStoryEntryCardRemainsNonBlocking() {
        assertFalse(Gate.label("Create story"))
        for (kind in listOf(Kind.BUTTON, Kind.ROW)) {
            val feed = screen(
                Row(2, Kind.BUTTON, "What's on your mind?"),
                Row(1, kind, "Create story"),
                Row(3, Kind.TEXT, "Priya posted a photo"),
                title = "Home",
            )
            assertNull("Create story ($kind)", Gate.risk(click, feed))
        }
    }

    @Test fun shareNowWithCaptionOrPostPreviewIsApprovablePost() {
        for (label in listOf("Share now", "Share to Feed", "Share to a group")) {
            val withCaption = screen(
                Row(2, Kind.FIELD, "", value = "Check out this weekend trail!", hint = "Say something about this..."),
                Row(1, Kind.BUTTON, label),
            )
            assertNotNull(label, Gate.risk(click, withCaption))
            val captioned = read(withCaption)
            assertEquals(label, Deed.POST, captioned.deed)
            assertEquals("Check out this weekend trail!", captioned.body)
            assertTrue(label, captioned.yes)
        }

        val withPreviewCode = screen(
            Row(2, Kind.FIELD, "", value = "", hint = "Say something about this..."),
            Row(3, Kind.TEXT, "Local Bakery: Fresh croissants until noon", code = "content_preview_text"),
            Row(1, Kind.BUTTON, "Share now"),
        )
        val previewed = read(withPreviewCode)
        assertEquals(Deed.POST, previewed.deed)
        assertEquals(listOf("Local Bakery: Fresh croissants until noon"), previewed.things)
        assertTrue(previewed.yes)

        val withCaptionAndPreview = screen(
            Row(2, Kind.FIELD, "", value = "Heading over now", hint = "Say something about this..."),
            Row(3, Kind.TEXT, "Local Bakery: Fresh croissants until noon", code = "post_preview"),
            Row(1, Kind.BUTTON, "Share now"),
        )
        val both = read(withCaptionAndPreview)
        assertEquals(Deed.POST, both.deed)
        assertEquals("Heading over now", both.body)
        assertEquals(listOf("Local Bakery: Fresh croissants until noon"), both.things)
        assertTrue(both.yes)

        val withDialogPreview = screen(
            Row(2, Kind.FIELD, "", value = "", hint = "Say something about this..."),
            Row(1, Kind.BUTTON, "Share now"),
            dialog = listOf("Priya's post: Weekend hike photos", "Share now"),
        )
        val dialogAsked = read(withDialogPreview)
        assertEquals(Deed.POST, dialogAsked.deed)
        assertEquals(listOf("Priya's post: Weekend hike photos"), dialogAsked.things)
        assertTrue(dialogAsked.yes)
    }

    @Test fun shareToStoryAndAddToStoryWithPhotoPreviewIsApprovable() {
        for (label in listOf("Add to story", "Add to your story", "Share to story", "Share to your story")) {
            val bareStory = screen(
                Row(2, Kind.IMAGE, "Sunset beach photo"),
                Row(1, Kind.BUTTON, label),
                title = "Story",
            )
            val asked = read(bareStory)
            assertEquals(label, Deed.POST, asked.deed)
            assertEquals(listOf("Sunset beach photo"), asked.things)
            assertTrue(label, asked.yes)

            val attachedPreviewStory = screen(
                Row(2, Kind.IMAGE, "Photo", code = "media_preview"),
                Row(1, Kind.BUTTON, label),
                app = "Instagram",
                pack = "com.instagram.android",
                title = "Story",
            )
            val igAsked = read(attachedPreviewStory)
            assertEquals(label, Deed.POST, igAsked.deed)
            assertEquals(listOf("Photo"), igAsked.things)
            assertTrue(label, igAsked.yes)
        }

        for (hint in listOf("Say something about this...", "What's on your mind?")) {
            for (label in listOf("Share to your story", "Add to your story", "Post")) {
                val composerWithEmptyBox = screen(
                    Row(2, Kind.FIELD, "", value = "", hint = hint),
                    Row(3, Kind.IMAGE, "Beach photo"),
                    Row(1, Kind.BUTTON, label),
                )
                val asked = read(composerWithEmptyBox)
                assertEquals("$hint / $label", Deed.POST, asked.deed)
                assertEquals(listOf("Beach photo"), asked.things)
                assertTrue("$hint / $label", asked.yes)
            }
        }
    }

    @Test fun shareNowWithNothingVisibleForcesManualReview() {
        val empty = screen(Row(1, Kind.BUTTON, "Share now"))
        assertNotNull(Gate.risk(click, empty))
        val bare = read(empty)
        assertEquals(Deed.POST, bare.deed)
        assertEquals(setOf(Part.WHAT), bare.unknown)
        assertFalse(bare.yes)

        val emptyComposer = screen(
            Row(2, Kind.IMAGE, "Profile picture"),
            Row(3, Kind.FIELD, "", value = "", hint = "Say something about this..."),
            Row(1, Kind.BUTTON, "Share now"),
        )
        val composerAsked = read(emptyComposer)
        assertEquals(Deed.POST, composerAsked.deed)
        assertEquals(setOf(Part.WHAT), composerAsked.unknown)
        assertFalse(composerAsked.yes)

        val genericDialog = screen(
            Row(1, Kind.BUTTON, "Share now"),
            Row(2, Kind.BUTTON, "Cancel"),
            dialog = listOf("Are you sure?", "Share now", "Cancel"),
        )
        val dialogAsked = read(genericDialog)
        assertEquals(Deed.POST, dialogAsked.deed)
        assertEquals(setOf(Part.WHAT), dialogAsked.unknown)
        assertFalse(dialogAsked.yes)
    }
}
