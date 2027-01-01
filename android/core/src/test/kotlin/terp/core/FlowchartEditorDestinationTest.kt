package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class FlowchartEditorDestinationTest {
    private val docs = "Draw a flowchart of Start -> End in Google Docs"
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun docsDestinationKeepsTheWholeRequestTogether() {
        assertNull(read(docs))
        assertEquals(listOf(docs), Reflexes.split(docs))
        assertNull(read("Draw a flowchart of Start -> End in the Google Docs app"))
    }

    @Test fun sketchIntoWordIsForThePlanner() {
        assertNull(read("Sketch a flowchart of Start → Review into Microsoft Word"))
    }

    @Test fun usingSlidesIsForThePlanner() {
        assertNull(read("Make a flowchart of A -> B using Google Slides"))
    }

    @Test fun editorNamesCanBeLabels() {
        assertEquals(Move.Tell("[ Google Docs ]\n  ↓\n[ Review ]"),
            read("Draw a flowchart of Google Docs -> Review"))
        assertEquals(Move.Tell("[ Edit in Google Docs ]\n  ↓\n[ Microsoft Word ]"),
            read("Draw a flowchart of Edit in Google Docs -> Microsoft Word"))
    }

    @Test fun actionLabelsStayInTheDraft() = runBlocking {
        val request = "Draft a flowchart of Start -> call Sam -> open Maps"
        val expected = "[ Start ]\n  ↓\n[ call Sam ]\n  ↓\n[ open Maps ]"
        assertEquals(Move.Tell(expected), read(request))
        val phone = FakePhone()
        val result = Pilot(phone, phone, { null }, { null }, { false }).run(request)
        assertEquals(Status.ANSWER, result.status)
        assertEquals(expected, result.words)
        assertFalse(result.usedModel)
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
    }

    @Test fun plannerReceivesTheDocsRequestBeforeAnyPhoneAction() = runBlocking {
        val phone = FakePhone()
        val prompts = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Test"
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                prompts += text
                return """{"do":"ask","say":"Which document?"}""".also(onText)
            }
        }
        val result = Pilot(phone, phone, { brain }, { null }, { false }).run(docs)
        assertEquals(Status.ASK, result.status)
        assertTrue(result.usedModel)
        assertTrue(docs in prompts.single())
        assertTrue(phone.did.isEmpty())
        assertTrue(phone.served.isEmpty())
    }
}
