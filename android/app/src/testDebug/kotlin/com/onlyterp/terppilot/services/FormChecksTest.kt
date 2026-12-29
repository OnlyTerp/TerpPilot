package com.onlyterp.terppilot.services

import com.onlyterp.terppilot.hands.Page
import org.junit.Assert.*
import org.junit.Test
import terp.core.Kind
import terp.core.Move
import terp.core.Reflexes
import terp.core.Row
import terp.core.Step
import terp.core.Trouble

class FormChecksTest {
    private val first = "example.first" to "Compose"
    private val second = "example.second" to "Compose"

    @Test fun `the selected default may handle a draft but a resolver may not`() {
        val both = listOf(first, second)
        assertTrue(isHandler(second.first, second.second, both))
        assertFalse(isHandler("android", "Resolver", both))
        assertFalse(isHandler("example.chooser", "Resolver", both))
        assertFalse(isHandler(first.first, "Chooser", both))
    }

    @Test fun `a disabled activity is not replaced by another app`() {
        assertTrue(isHandler(first.first, first.second, listOf(first)))
        assertFalse(isHandler(first.first, first.second, listOf(second)))
        assertFalse(isHandler(first.first, first.second, emptyList()))
    }

    @Test fun `alarm options must not silently become a plain alarm`() {
        fun alarm(key: String, value: Any) = Step("do" to "alarm", "time" to "07:00", key to value)
        assertEquals("work", clockLabel(alarm("for", "work")))
        for (step in listOf(alarm("days", listOf("someday")), alarm("days", "Monday"), alarm("vibrate", false), alarm("repeat", true))) {
            assertThrows(Trouble::class.java) { clockLabel(step) }
        }
        // Everything that a short request makes of an alarm goes through.
        for (words in listOf("set an alarm for 7:10 am on weekdays", "wake me up at 7 am every day", "set an alarm for 7 am")) {
            val step = (Reflexes.read(words, null, emptyList()) as Move.Do).steps.single()
            assertEquals(words, step.string("for").orEmpty(), clockLabel(step))
        }
        assertEquals("work", clockLabel(Step("do" to "alarm", "time" to "07:00", "for" to "work", "days" to listOf("mon", "fri"))))
    }

    @Test fun `weekdays are not a label on a one time alarm`() {
        // The short requests leave these to a brain, and what a brain writes is checked here again.
        for (day in listOf("weekdays", "Monday", "next Sunday", "weekends", "next weekend", "this weekend")) {
            assertNull(day, Reflexes.read("Set an alarm for 7 am for $day", null, emptyList()))
            assertThrows(day, Trouble::class.java) { clockLabel(Step("do" to "alarm", "time" to "07:00", "for" to day)) }
        }
        for (name in listOf("weekday alarm", "work every Monday"))
            assertThrows(name, Trouble::class.java) { clockLabel(Step("do" to "alarm", "time" to "07:00", "for" to name)) }
    }

    @Test fun `timers keep their labels and cancellation still goes to Clock`() {
        assertEquals("pasta", clockLabel(Step("do" to "timer", "seconds" to 60, "for" to "pasta")))
        assertEquals("", clockLabel(Step("do" to "timer", "cancel" to "pasta")))
        assertThrows(Trouble::class.java) { clockLabel(Step("do" to "timer", "minutes" to 5, "vibrate" to true)) }
    }

    private val event = Step("do" to "event", "title" to "Lunch", "start" to "2030-01-01T12:00", "place" to "Park")
    private val title = Row(1, Kind.FIELD, "Title", "Lunch")
    private val place = Row(2, Kind.FIELD, "Location", "Park")

    @Test fun `a calendar landing page is not an event form`() {
        assertTrue(showsEvent(listOf(title, place), event))
        assertTrue(showsEvent(listOf(title), Step("do" to "event", "title" to "Lunch")))
        assertFalse(showsEvent(emptyList(), event))
        assertFalse(showsEvent(listOf(title.copy(kind = Kind.TEXT), place), event))
        assertFalse(showsEvent(listOf(title.copy(value = ""), place), event))
        assertFalse(showsEvent(listOf(title.copy(enabled = false), place), event))
        assertFalse(showsEvent(listOf(title.copy(secret = true), place), event))
    }

    @Test fun `a location must appear separately when requested`() {
        assertTrue(showsEvent(listOf(place, title), event))
        assertFalse(showsEvent(listOf(title), event))
        assertFalse(showsEvent(listOf(title, place.copy(value = "Zoo")), event))
        assertFalse(showsEvent(listOf(title), Step("do" to "event", "title" to "Lunch", "place" to "Lunch")))
    }

    @Test fun `a draft cannot be inferred from an app opening or a contact name`() {
        val number = "2025550111"
        val editor = Row(1, Kind.AREA, "Message", "Lunch")
        val person = Row(2, Kind.TEXT, number, code = "conversation_title")
        assertTrue(showsDraft(listOf(person, editor), number, "Lunch"))
        assertFalse(showsDraft(listOf(person.copy(label = "Mia"), editor), number, "Lunch"))
        assertFalse(showsDraft(emptyList(), number, "Lunch"))
        assertTrue(showsNumber(listOf(title.copy(value = number)), number))
        assertFalse(showsNumber(listOf(person), number))
    }
}
