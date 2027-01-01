package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class GoogleAppCommandScopeTest {
    private val messagesRequest = "Google Messages search for rent receipts"

    @Test fun appCommandsStayOutOfWebSearch() {
        for (text in listOf(
            messagesRequest,
            "Google Contacts look up Taylor",
            "Google Phone show missed calls",
            "Google Calculator open history",
            "google messages FIND receipts",
            "Google Contacts please look for Taylor"
        )) {
            assertNull(text, Reflexes.read(text, null, emptyList()))
        }
    }

    @Test fun messagesSearchWithoutAModelLeavesThePhoneUntouched() = runBlocking {
        val phone = FakePhone()
        Pilot(phone, phone, { null }, { null }, { false }).run(messagesRequest)
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
    }

    @Test fun informationalAndExplicitWebSearchesStillWork() {
        for ((text, query) in listOf(
            "google phone repair near me" to "phone+repair+near+me",
            "google phone finder" to "phone+finder",
            "search Google for Google Messages" to "Google+Messages",
            "google \"Messages search for rent receipts\"" to "Messages+search+for+rent+receipts"
        )) {
            val step = (Reflexes.read(text, null, emptyList()) as Move.Do).steps.single()
            assertEquals(text, "go", step.act)
            assertEquals(text, "https://www.google.com/search?q=$query", step.string("url"))
        }
    }
}
