package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class NamedCopyBoundaryTest {
    private val prefix = "Draft an email to first@example.org subject "
    private fun read(fields: String) = Reflexes.read(prefix + fields, null, emptyList())
    private fun draft(body: String) = Move.Do(listOf(Step("do" to "app", "kind" to "email",
        "to" to "first@example.org", "subject" to "Plan", "text" to body)))

    @Test fun namedCopiesCannotBecomeVisibleSubjectOrBodyText() {
        for (copy in listOf("BCC: Taylor Lee", "CC : Taylor", "bcc Taylor")) {
            assertNull(copy, read("Plan $copy body Hello"))
            assertNull(copy, read("Plan body Hello $copy"))
        }
    }

    @Test fun aVolumeMeasurementStaysInTheBody() {
        val body = "Use 100 cc of water"
        assertEquals(draft(body), read("Plan body $body"))
    }

    @Test fun quotedCopyTextIsReviewedLiterallyAndDenialOpensNothing() = runBlocking {
        val body = "Hello BCC: Taylor Lee"
        val fields = "Plan body \"$body\""
        assertEquals(draft(body), read(fields))

        val phone = FakePhone()
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { hold ->
            holds += hold
            false
        })
        assertEquals(Status.DECLINED, pilot.run(prefix + fields).status)
        val hold = holds.single()
        assertEquals(Event.Hold.Action.DRAFT, hold.action)
        assertTrue(body in hold.question)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
    }
}
