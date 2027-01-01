package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*

class FacebookSocialActionsTest {
    private val click = Step("do" to "click", "id" to 1)

    private fun facebook(vararg rows: Row, title: String = "Facebook", dialog: List<String>? = null) =
        FakePhone(rows.toList(), "Facebook", "com.facebook.katana").also {
            it.title = title
            it.dialog = dialog
        }

    private fun read(phone: FakePhone, id: Int = 1): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to "click", "id" to id), seen, seen.row(id))!!
    }

    @Test fun makeAdminAddMembersAndEventRsvpRequireApproval() {
        for (label in listOf("Make admin", "Make group admin", "Promote to admin", "RSVP", "RSVP Going", "RSVP Interested")) {
            assertTrue(label, Gate.label(label))
            val phone = facebook(Row(1, Kind.BUTTON, label, box = Box(40, 400, 400, 480)), title = "Summer BBQ")
            assertNotNull(label, Gate.riskPrompt(click, phone))
        }

        for (pack in listOf("com.facebook.katana", "com.facebook.orca", "com.whatsapp")) {
            for (label in listOf("Add members", "Add to group", "Add people")) {
                val phone = FakePhone(listOf(Row(1, Kind.BUTTON, label, box = Box(40, 400, 400, 480))), "Social", pack)
                assertNotNull("$pack/$label", Gate.riskPrompt(click, phone))
            }
        }

        // Event page with both Going and Interested controls gates Going, Interested, and Can't go.
        val eventPage = facebook(
            Row(1, Kind.BUTTON, "Going", box = Box(40, 500, 320, 580)),
            Row(2, Kind.BUTTON, "Interested", box = Box(340, 500, 680, 580)),
            Row(3, Kind.BUTTON, "Can't go", box = Box(700, 500, 1020, 580)),
            title = "Summer BBQ",
        )
        for (id in listOf(1, 2, 3)) {
            val step = Step("do" to "click", "id" to id)
            assertNotNull("Event RSVP id=$id must require approval", Gate.riskPrompt(step, eventPage))
            val asked = read(eventPage, id)
            assertTrue("Event RSVP id=$id should be approvable", asked.socialAction && asked.yes)
        }

        // Event heading alone also gates Going.
        val eventHeading = facebook(Row(1, Kind.BUTTON, "Going", box = Box(40, 500, 320, 580)), title = "Event details")
        assertNotNull(Gate.riskPrompt(click, eventHeading))
    }

    @Test fun goingAndInterestedOutsideEventContextStayNonBlocking() {
        val feedInterested = facebook(
            Row(1, Kind.BUTTON, "Interested", box = Box(40, 500, 340, 580)),
            Row(2, Kind.TAB, "Events", box = Box(40, 1800, 260, 1900)),
            title = "Feed",
        )
        assertNull(Gate.riskPrompt(click, feedInterested))
        assertFalse(read(feedInterested).let { it.socialAction || it.yes })

        val nonEventGoing = FakePhone(listOf(Row(1, Kind.BUTTON, "Going", box = Box(40, 500, 300, 580))), "Maps", "com.google.android.apps.maps")
        assertNull(Gate.riskPrompt(click, nonEventGoing))
        assertFalse(read(nonEventGoing).let { it.socialAction || it.yes })

        val nonEventCantGo = FakePhone(listOf(Row(1, Kind.BUTTON, "Can't go", box = Box(40, 500, 300, 580))), "Notes", "example.notes")
        assertNull(Gate.riskPrompt(click, nonEventCantGo))

        val nonSocialAddPeople = FakePhone(listOf(Row(1, Kind.BUTTON, "Add people", box = Box(40, 500, 360, 580))), "Notes", "example.notes")
        assertNull(Gate.riskPrompt(click, nonSocialAddPeople))
    }

    @Test fun blockUnfriendLeaveGroupJoinGroupAddFriendWithTargetAreApprovable() {
        for (label in listOf("Block Alex", "Unfriend Alex", "Report spam", "Remove Alex from group", "Make Alex admin",
            "Make Maria de la Cruz a group admin", "Promote Alex to admin", "Promote Alex to group admin")) {
            val phone = facebook(Row(1, Kind.BUTTON, label, box = Box(40, 400, 440, 480)))
            assertNotNull(label, Gate.riskPrompt(click, phone))
            val asked = read(phone)
            assertTrue(label, asked.socialAction)
            assertTrue(label, asked.yes)
            assertTrue(label, Gate.knownPress(asked))
        }

        // Target from page heading.
        for ((title, label) in listOf(
            "Austin Hiking Club" to "Leave group",
            "Austin Hiking Club" to "Join group",
            "Alex Rivera" to "Add friend",
            "Alex Rivera" to "Make group admin",
        )) {
            val phone = facebook(Row(1, Kind.BUTTON, label, box = Box(40, 400, 440, 480)), title = title)
            assertNotNull("$title/$label", Gate.riskPrompt(click, phone))
            val asked = read(phone)
            assertTrue("$title/$label", asked.socialAction && asked.yes)
        }

        // Target from confirmation dialog.
        val leaveDialog = facebook(
            Row(1, Kind.BUTTON, "Leave group", box = Box(600, 1000, 960, 1080)),
            Row(2, Kind.BUTTON, "Cancel", box = Box(120, 1000, 480, 1080)),
            dialog = listOf("Leave Austin Hiking Club?", "Cancel", "Leave group"),
        )
        assertTrue(read(leaveDialog).let { it.socialAction && it.yes })

        // Target from top header bar.
        val exitChat = FakePhone(
            listOf(
                Row(90, Kind.BUTTON, "Back", box = Box(0, 80, 150, 200)),
                Row(91, Kind.TEXT, "Family Chat", box = Box(200, 80, 620, 200)),
                Row(1, Kind.BUTTON, "Exit group", box = Box(40, 600, 440, 680)),
            ),
            "WhatsApp",
            "com.whatsapp",
        )
        assertTrue(read(exitChat).let { it.socialAction && it.yes })

        // Clean-screen guard rejects partial, secret, and payment screens even with a named target.
        val base = Seen.read(facebook(Row(1, Kind.BUTTON, "Block Alex", box = Box(40, 400, 440, 480))), 1080, 1920)
        for (unsafe in listOf(
            base.copy(partial = true),
            base.copy(rows = base.rows + Row(2, Kind.FIELD, "Password", secret = true)),
            base.copy(rows = base.rows + Row(2, Kind.TEXT, "Payment")),
            base.copy(rows = base.rows + Row(2, Kind.TEXT, "Total $25.00")),
        )) {
            val asked = Facts.read(click, unsafe, unsafe.row(1))!!
            assertFalse("Unsafe screen must deny socialAction: $unsafe", asked.socialAction)
            assertFalse("Unsafe screen must deny yes: $unsafe", asked.yes)
        }
    }

    @Test fun bareBlockOrLeaveWithNoVisibleTargetStillFailsPartWhat() {
        for (label in listOf("Block", "Leave", "Leave group", "Unfriend", "Add friend", "Report", "Archive", "Submit", "Accept")) {
            val phone = facebook(Row(1, Kind.BUTTON, label, box = Box(40, 400, 400, 480)))
            val asked = read(phone)
            assertFalse(label, asked.socialAction)
            assertFalse(label, asked.yes)
            assertTrue(label, Part.WHAT in asked.unknown)
        }

        val vagueDialog = facebook(
            Row(1, Kind.BUTTON, "Block", box = Box(600, 1000, 960, 1080)),
            Row(2, Kind.BUTTON, "Cancel", box = Box(120, 1000, 480, 1080)),
            dialog = listOf("Are you sure?", "Cancel", "Block"),
        )
        val vagueAsked = read(vagueDialog)
        assertFalse(vagueAsked.socialAction)
        assertFalse(vagueAsked.yes)
        assertTrue(Part.WHAT in vagueAsked.unknown)
    }

    @Test fun twinAddFriendButtonExtractsAdjacentPerson() {
        val people = facebook(
            Row(2, Kind.TEXT, "Jordan Lee", box = Box(40, 300, 500, 380)),
            Row(1, Kind.BUTTON, "Add friend", box = Box(560, 300, 820, 380)),
            Row(3, Kind.BUTTON, "Remove", box = Box(840, 300, 1040, 380)),
            Row(4, Kind.TEXT, "Casey Morgan", box = Box(40, 500, 500, 580)),
            Row(5, Kind.BUTTON, "Add friend", box = Box(560, 500, 820, 580)),
            Row(6, Kind.BUTTON, "Remove", box = Box(840, 500, 1040, 580)),
        )

        val jordanAsked = read(people, id = 1)
        assertTrue(jordanAsked.socialAction)
        assertTrue(jordanAsked.yes)
        assertEquals(listOf("Jordan Lee"), jordanAsked.things)
        val jordanPrompt = Gate.riskPrompt(Step("do" to "click", "id" to 1), people)!!.checked(jordanAsked).render(Line::toString)
        assertTrue(jordanPrompt, "Jordan Lee" in jordanPrompt)
        assertFalse(jordanPrompt, "Casey Morgan" in jordanPrompt)

        val caseyAsked = read(people, id = 5)
        assertTrue(caseyAsked.socialAction)
        assertTrue(caseyAsked.yes)
        assertEquals(listOf("Casey Morgan"), caseyAsked.things)
        val caseyPrompt = Gate.riskPrompt(Step("do" to "click", "id" to 5), people)!!.checked(caseyAsked).render(Line::toString)
        assertTrue(caseyPrompt, "Casey Morgan" in caseyPrompt)
        assertFalse(caseyPrompt, "Jordan Lee" in caseyPrompt)

        assertNotEquals(jordanAsked, caseyAsked)

        // Twin Add friend buttons with no adjacent person names still fail Part.WHAT.
        val unnamedTwins = facebook(
            Row(1, Kind.BUTTON, "Add friend", box = Box(560, 300, 820, 380)),
            Row(5, Kind.BUTTON, "Add friend", box = Box(560, 500, 820, 580)),
        )
        val unnamedAsked = read(unnamedTwins, id = 1)
        assertFalse(unnamedAsked.socialAction)
        assertFalse(unnamedAsked.yes)
        assertTrue(Part.WHAT in unnamedAsked.unknown)
    }
}
