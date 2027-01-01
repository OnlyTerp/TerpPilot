package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PrivateScreenLandingTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        private var turn = 0
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies.getOrElse(turn++) { "" }.also(onText)
    }

    private class TrackedPhone(
        rows: List<Row>,
        app: String = "Notes",
        pack: String = "example.notes",
    ) : FakePhone(rows, app, pack) {
        var currentCalls = 0
        override fun current() = super.current().also { currentCalls++ }
    }

    private fun pilot(phone: FakePhone, vararg replies: String) =
        Pilot(phone, phone, { Prepared(*replies) }, { null }, { true })

    @Test fun pressLandingOnSignInUrlStopsOnFirstReadWithPrivacyMessage() = runBlocking {
        var readsAtPress = 0
        var checksAtPress = 0
        val phone = TrackedPhone(
            listOf(Row(1, Kind.BUTTON, "Continue")),
            app = "Browser",
            pack = "example.browser",
        ).apply {
            onPress = {
                url = "https://accounts.example/signin?token=abc"
                readsAtPress = reads
                checksAtPress = currentCalls
            }
        }

        val result = pilot(
            phone,
            """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Account"}],"say":"Opened."}""",
        ).run("Open the account page")

        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(Line.Key.NO_SIGN_IN_PAGE.english in result.say)
        assertEquals(listOf("press Continue"), phone.did)
        assertEquals(readsAtPress, phone.reads)
        assertEquals(1, phone.currentCalls - checksAtPress)
    }

    @Test fun pressLandingOnClosedAppStopsImmediately() = runBlocking {
        for (reason in listOf("Private.", Line(Line.Key.PRIVATE_STAY_OUT).toString())) {
            var readsAtPress = 0
            var checksAtPress = 0
            val phone = TrackedPhone(listOf(Row(1, Kind.BUTTON, "Options"))).apply {
                onPress = {
                    closed = reason
                    readsAtPress = reads
                    checksAtPress = currentCalls
                }
            }

            val result = pilot(
                phone,
                """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Settings"}],"say":"Opened."}""",
            ).run("Open the extra panel")

            assertEquals(Status.UNPROVEN, result.status)
            if (reason == Line(Line.Key.PRIVATE_STAY_OUT).toString()) {
                assertTrue(Line.Key.PRIVATE_STAY_OUT.english in result.say)
            }
            assertEquals(listOf("press Options"), phone.did)
            assertEquals(readsAtPress, phone.reads)
            assertEquals(1, phone.currentCalls - checksAtPress)
        }
    }

    @Test fun checkboxOpeningPrivateScreenAbortsFlippedImmediately() = runBlocking {
        // Immediate private transition after checkbox press aborts in landed().
        var immediateReads = 0
        var immediateChecks = 0
        val immediatePhone = TrackedPhone(
            listOf(Row(1, Kind.CHECKBOX, "Weekly reminders", selected = false)),
        ).apply {
            onPress = {
                closed = "Private."
                immediateReads = reads
                immediateChecks = currentCalls
            }
        }
        val immediateResult = pilot(
            immediatePhone,
            """{"do":"click","id":1}{"do":"done","expect":[{"id":1,"selected":true}],"say":"Enabled."}""",
        ).run("Enable the reminder for each week")
        assertEquals(Status.UNPROVEN, immediateResult.status)
        assertEquals(listOf("press Weekly reminders"), immediatePhone.did)
        assertEquals(immediateReads, immediatePhone.reads)
        assertEquals(1, immediatePhone.currentCalls - immediateChecks)

        // Private screen appearing during flipped() polling aborts on the first blocked poll, not after 20 polls.
        var readsAtPress = 0
        var checksAtPress = 0
        val delayedPhone = TrackedPhone(
            listOf(Row(1, Kind.CHECKBOX, "Weekly reminders", selected = false)),
        ).apply {
            onPress = {
                readsAtPress = reads
                checksAtPress = currentCalls
                var postReads = 0
                onRead = {
                    if (++postReads == 2) closed = "Private."
                }
            }
        }
        val delayedResult = pilot(
            delayedPhone,
            """{"do":"click","id":1}{"do":"done","expect":[{"id":1,"selected":true}],"say":"Enabled."}""",
        ).run("Enable the reminder for each week")
        assertEquals(Status.UNPROVEN, delayedResult.status)
        assertEquals(listOf("press Weekly reminders"), delayedPhone.did)
        assertEquals(2, delayedPhone.reads - readsAtPress)
        assertEquals(2, delayedPhone.currentCalls - checksAtPress)
    }

    @Test fun transientNonBlockedTroubleStillRetriesUntilLoaded() = runBlocking {
        var transientAttempts = 0
        val phone = TrackedPhone(listOf(Row(1, Kind.BUTTON, "Open"))).apply {
            onPress = {
                onRead = {
                    if (++transientAttempts <= 3) throw Trouble("Loading")
                    if (row(2) == null) rows = rows + Row(2, Kind.TEXT, "Details ready")
                }
            }
        }

        val result = pilot(
            phone,
            """{"do":"click","id":1}{"do":"done","expect":[{"shows":"Details ready"}],"say":"Opened."}""",
        ).run("Show the details")

        assertEquals(Status.DONE, result.status)
        assertEquals(listOf("press Open"), phone.did)
        assertTrue(transientAttempts >= 4)
        assertEquals("Details ready", phone.row(2)?.label)
    }
}
