package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StalePostActionSnapshotTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = false
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"Unexpected turn."}""" }.also(onText)
        }
        override fun fresh() {}
    }

    private fun baseRows() = listOf(
        Row(1, Kind.BUTTON, "Next"),
        Row(2, Kind.TEXT, "Item 1"),
    )

    @Test fun scrollSettledFailureYieldingNullClearsIdsAndBlocksChainedClick() = runBlocking {
        val phone = object : FakePhone(baseRows()) {
            private var nullReads = 0

            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                nullReads = 3
            }

            override fun current(): Screen? =
                if (nullReads > 0) {
                    nullReads--
                    null
                } else {
                    super.current()
                }

            override fun press(row: Row) {
                super.press(row)
                if (row.id == 1) rows += Row(3, Kind.TEXT, "Opened")
            }
        }
        val didBeforeTurn2 = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override val sees = false
            val asked = mutableListOf<String>()
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                val reply = when (asked.size) {
                    1 -> """{"do":"scroll","way":"down"}{"do":"click","id":1}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    else -> {
                        didBeforeTurn2 += phone.did
                        """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    }
                }
                return reply.also(onText)
            }
            override fun fresh() {}
        }

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { error("Unexpected approval") }).run("find the next entry")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, brain.asked.size)
        assertEquals(listOf("scroll down"), didBeforeTurn2)
        assertTrue(brain.asked[1], Line.Key.SCREEN_CHANGED_LOOK.english in brain.asked[1])
        assertEquals(listOf("scroll down", "press Next"), phone.did)
    }

    @Test fun scrollSettledFailureYieldingPartialClearsIdsAndBlocksChainedClick() = runBlocking {
        val phone = object : FakePhone(baseRows()) {
            private var partialReads = 0

            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                partialReads = 3
            }

            override fun read() {
                partial = if (partialReads > 0) {
                    partialReads--
                    true
                } else {
                    false
                }
                super.read()
            }

            override fun press(row: Row) {
                super.press(row)
                if (row.id == 1) rows += Row(3, Kind.TEXT, "Opened")
            }
        }
        val didBeforeTurn2 = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override val sees = false
            val asked = mutableListOf<String>()
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                val reply = when (asked.size) {
                    1 -> """{"do":"scroll","way":"down"}{"do":"click","id":1}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    else -> {
                        didBeforeTurn2 += phone.did
                        """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    }
                }
                return reply.also(onText)
            }
            override fun fresh() {}
        }

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { error("Unexpected approval") }).run("find the next entry")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, brain.asked.size)
        assertEquals(listOf("scroll down"), didBeforeTurn2)
        assertTrue(brain.asked[1], Line.Key.SCREEN_CHANGED_LOOK.english in brain.asked[1])
        assertEquals(listOf("scroll down", "press Next"), phone.did)
    }

    @Test fun checkboxWriteFollowedByNullReadClearsIdsAndShown() = runBlocking {
        // Tracked checkbox write: post-flip null read prevents any chained click.
        val writePhone = object : FakePhone(listOf(
            Row(1, Kind.CHECKBOX, "Dark mode", selected = false),
            Row(2, Kind.BUTTON, "Next"),
        )) {
            private var nullOnSecondPostPress = 0

            override fun press(row: Row) {
                super.press(row)
                if (row.id == 1) nullOnSecondPostPress = 2
            }

            override fun current(): Screen? =
                when (nullOnSecondPostPress) {
                    2 -> {
                        nullOnSecondPostPress = 1
                        super.current()
                    }
                    1 -> {
                        nullOnSecondPostPress = 0
                        null
                    }
                    else -> super.current()
                }
        }
        val writeBrain = Prepared("""{"do":"click","id":1}{"do":"click","id":2}{"do":"done","expect":[{"shows":"Opened"}]}""")
        val writeResult = withTimeout(5000) {
            Pilot(writePhone, writePhone, { writeBrain }, { null }, { error("Unexpected approval") }).run("finish setting up dark mode")
        }
        assertEquals(Status.UNPROVEN, writeResult.status)
        assertEquals(listOf("press Dark mode"), writePhone.did)

        // Unknown-state checkbox click followed by null read clears ids and shown before chained click.
        val phone = object : FakePhone(listOf(
            Row(1, Kind.CHECKBOX, "Dark mode", selected = null),
            Row(2, Kind.BUTTON, "Next"),
        )) {
            private var nullReads = 0

            override fun press(row: Row) {
                super.press(row)
                if (row.id == 1) nullReads = 1
                if (row.id == 2) rows += Row(3, Kind.TEXT, "Opened")
            }

            override fun current(): Screen? =
                if (nullReads > 0) {
                    nullReads--
                    null
                } else {
                    super.current()
                }
        }
        val didBeforeTurn2 = mutableListOf<String>()
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            override val sees = false
            val asked = mutableListOf<String>()
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                asked += text
                val reply = when (asked.size) {
                    1 -> """{"do":"click","id":1}{"do":"click","id":2}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    else -> {
                        didBeforeTurn2 += phone.did
                        """{"do":"click","id":2}{"do":"done","expect":[{"shows":"Opened"}]}"""
                    }
                }
                return reply.also(onText)
            }
            override fun fresh() {}
        }

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { error("Unexpected approval") }).run("finish setting up dark mode")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, brain.asked.size)
        assertEquals(listOf("press Dark mode"), didBeforeTurn2)
        assertTrue(brain.asked[1], Line.Key.SCREEN_CHANGED_LOOK.english in brain.asked[1])
        assertEquals(listOf("press Dark mode", "press Next"), phone.did)
    }

    @Test fun normalScrollOnCompleteSamePagePreservesIdsForChainedAction() = runBlocking {
        val phone = object : FakePhone(baseRows()) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                replace(Row(2, Kind.TEXT, "Item 2"))
            }

            override fun press(row: Row) {
                super.press(row)
                if (row.id == 1) rows += Row(3, Kind.TEXT, "Opened")
            }
        }
        val brain = Prepared("""{"do":"scroll","way":"down"}{"do":"click","id":1}{"do":"done","expect":[{"shows":"Opened"}]}""")

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { error("Unexpected approval") }).run("find the next entry")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(1, brain.asked.size)
        assertEquals(listOf("scroll down", "press Next"), phone.did)
    }

    @Test fun nonModelLocalScrollBehaviorUnchanged() = runBlocking {
        val completePhone = object : FakePhone(baseRows()) {
            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                replace(Row(2, Kind.TEXT, if (way == Way.DOWN) "Item 2" else "Item 1"))
            }
        }
        val completeResult = withTimeout(5000) {
            Pilot(completePhone, completePhone, { null }, { null }, { error("Unexpected approval") }).run("scroll down then scroll up")
        }
        assertEquals(Status.DONE, completeResult.status)
        assertEquals(listOf("scroll down", "scroll up"), completePhone.did)

        val transientNullPhone = object : FakePhone(baseRows()) {
            private var nullReads = 0

            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                if (way == Way.DOWN) nullReads = 3
            }

            override fun current(): Screen? =
                if (nullReads > 0) {
                    nullReads--
                    null
                } else {
                    super.current()
                }
        }
        val transientNullResult = withTimeout(5000) {
            Pilot(transientNullPhone, transientNullPhone, { null }, { null }, { error("Unexpected approval") }).run("scroll down then scroll up")
        }
        assertEquals(Status.DONE, transientNullResult.status)
        assertEquals(listOf("scroll down", "scroll up"), transientNullPhone.did)

        val transientPartialPhone = object : FakePhone(baseRows()) {
            private var partialReads = 0

            override fun scroll(way: Way, row: Row?) {
                super.scroll(way, row)
                if (way == Way.DOWN) partialReads = 3
            }

            override fun read() {
                partial = if (partialReads > 0) {
                    partialReads--
                    true
                } else {
                    false
                }
                super.read()
            }
        }
        val transientPartialResult = withTimeout(5000) {
            Pilot(transientPartialPhone, transientPartialPhone, { null }, { null }, { error("Unexpected approval") }).run("scroll down then scroll up")
        }
        assertEquals(Status.DONE, transientPartialResult.status)
        assertEquals(listOf("scroll down", "scroll up"), transientPartialPhone.did)
    }
}
