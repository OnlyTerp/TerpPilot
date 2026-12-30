package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PreviewRequestsTest {
    @Test fun shareNeedsOneReviewOfExactlyTheQuotedText() = runBlocking {
        val phone = FakePhone()
        val reviews = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { reviews.add(it); reviews.size == 1 })
        val request = "share text \"Tea  and open Maps!\""
        assertEquals(Status.DONE, pilot.run(request).status)
        assertEquals(Event.Hold.Action.SHARE, reviews.single().action)
        assertTrue(reviews.single().question.contains("Tea  and open Maps!"))
        assertEquals(Status.DECLINED, pilot.run(request).status)
        assertEquals("Tea  and open Maps!", phone.served.single().string("text"))
        assertTrue(phone.did.isEmpty())
        for (other in listOf("share this", "share text \"One\" and dial 2025550111", "share text \"One\" to Mia",
                "share text \"One\u202eTwo\"", "do not share text \"One\"")) {
            pilot.run(other)
        }
        assertEquals(2, reviews.size)
        assertEquals(1, phone.served.size)
    }

    @Test fun intentOnlyPhoneRejectsChainedActionsBeforeTheFirstHandoff() = runBlocking {
        val phone = object : FakePhone() { override val singleAction = true }
        val pilot = Pilot(phone, phone, { null }, { null }, { fail(it.question); false })
        val result = pilot.run("volume up and set a timer for five minutes")
        assertEquals(Status.FAIL, result.status)
        assertTrue(result.say.contains("one thing"))
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
    }

    @Test fun localNotesCanBeReadAndOnlyAnExactNoteCanBeForgotten() = runBlocking {
        val phone = FakePhone()
        val events = mutableListOf<Event>()
        val pilot = Pilot(phone, phone, { null }, { null }, { false }, events::add)
        phone.onServe = { "I parked on level 4" }
        val result = pilot.run("show my notes")
        assertEquals("I parked on level 4", result.say)
        assertTrue(result.localOnly)
        val read = events.filterIsInstance<Event.Did>().single()
        assertTrue(read.ok)
        assertFalse(read.what.contains("level 4"))
        assertEquals(Status.DECLINED, pilot.run("forget note \"I parked on level 4\"").status)
        assertEquals("notes", phone.served.single().string("kind"))
        assertTrue(phone.did.isEmpty())
    }
}
