package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class LongExactForgetTest {
    private val n = "n".repeat(400)
    private val request = "forget note \"$n\""
    private val notes = Notes(MemoryStore())
    private val phone = FakePhone().apply {
        onServe = { step ->
            assertEquals("forget", step.act)
            assertTrue(notes.remove(step.string("note")!!))
            "Forgotten"
        }
    }

    private fun read(said: String) = Reflexes.read(said, null, emptyList())

    @Test fun aFreshRequestNamesTheWholeSavedNote() {
        val saved = MemoryRequests.read("Remember that $n")!!
        val forget = (read(request) as Move.Do).steps.single()
        assertEquals("forget", forget.act)
        assertEquals(n, saved.string("note"))
        assertEquals(saved.string("note"), forget.string("note"))
    }

    @Test fun decliningLeavesTheNoteIntact() = runBlocking {
        notes.add(n)
        val reviews = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { reviews.add(it); false })
        assertEquals(Status.DECLINED, pilot.run(request).status)
        val review = reviews.single()
        assertEquals(Event.Hold.Action.FORGET, review.action)
        assertTrue(review.question.contains(n))
        assertTrue(phone.served.isEmpty())
        assertEquals(listOf(n), notes.all)
    }

    @Test fun approvingRemovesOnlyTheExactNote() = runBlocking {
        val other = "$n more"
        notes.add(n)
        notes.add(other)
        val reviews = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { reviews.add(it); true })
        assertEquals(Status.DONE, pilot.run(request).status)
        assertEquals(Event.Hold.Action.FORGET, reviews.single().action)
        assertEquals(n, phone.served.single().string("note"))
        assertEquals(listOf(other), notes.all)
    }

    @Test fun onlyACompleteExplicitRequestQualifies() {
        assertNull(read("$request then open Maps"))
        assertNull(read(request.dropLast(1)))
        assertNull(read("$request?"))
        assertNull(read("forget note \"tea\"?"))
        assertNull(read("forget note \"$n\u202e\""))
        assertNull(read("forget note \"${" ".repeat(400)}\""))
    }

    @Test fun onlyQuotedNotesWithinTheLimitCanExceedTheShortCommandCap() {
        val limit = "n".repeat(2000)
        val longest = read("forget the note “$limit”") as Move.Do
        assertEquals(limit, longest.steps.single().string("note"))
        assertNull(read("forget note \"${limit}n\""))
        assertNull(read("share text \"$n\""))
        val short = (read("forget note \"tea\"") as Move.Do).steps.single()
        assertEquals("forget", short.act)
        assertEquals("tea", short.string("note"))
    }
}
