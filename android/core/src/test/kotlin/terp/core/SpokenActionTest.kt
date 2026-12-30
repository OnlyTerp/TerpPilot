package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Event.Hold
import terp.core.Event.Hold.Action

class SpokenActionTest {
    private val facts = Asked(Asked.Deed.SEND, "Send", Asked.App("Messages", "test.messages"),
        to = listOf(Asked.Who("Example")), body = "Test")
    private val send = Hold("Send?", asked = facts, action = Action.SEND)

    @Test fun onlyAWholeReplyForThisActionCanApprove() {
        for ((card, verb) in listOf(send to "send", Hold("Open?", action = Action.OPEN) to "open",
            Hold("Draft?", action = Action.DRAFT) to "draft")) {
            for (reply in listOf("$verb it", "Yes, $verb it!")) {
                assertNull(Trust.answer(reply))
                assertEquals(true, Trust.confirmation(reply, "en-AU", card))
                assertNull(Trust.confirmation(reply, "fr", card))
                for (other in Action.values().filter { it != card.action })
                    assertNull(Trust.confirmation(reply, "en", card.copy(action = other)))
            }
        }
    }

    @Test fun ambiguousAndIncompleteAnswersCannotApprove() {
        for (reply in listOf("send it?", "yes send it but wait", "send it to someone else", "send it...",
            "do not send it", "yes send it twice", "send it or open it", "not yet", "no, send it"))
            assertNotEquals(reply, true, Trust.confirmation(reply, "en", send))
        for (other in listOf(null, facts.copy(deed = Asked.Deed.PAY), facts.copy(unknown = setOf(Asked.Part.WHO))))
            assertNull(Trust.confirmation("send it", "en", send.copy(asked = other)))
        assertEquals(false, Trust.confirmation("cancel", "en", send))
    }
}
