package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class GuidanceTest {
    private val start = Row(3, Kind.BUTTON, "Start", box = Box(40, 1400, 340, 1520))
    private val preview = listOf(Row(1, Kind.ROW, "Your location, Start location, Your location"), Row(2, Kind.ROW, "Central Station, Destination, Central Station"), start)
    private val guiding = listOf(Row(4, Kind.BUTTON, "Exit navigation"), Row(5, Kind.TEXT, "Turn left"))
    private fun maps(rows: List<Row> = preview) = FakePhone(rows, "Maps", "com.google.android.apps.maps")
    private fun pilot(phone: FakePhone, emit: (Event) -> Unit = {}) =
        Pilot(phone, object : Services by phone, TurnByTurn {
            override suspend fun startNavigation(step: Step, screen: Screen?) = phone.reply(step, screen)
        }, { error("A local route must not wait for a model") }, { null }, { false }, emit)

    @Test fun routePreviewNeedsOneStartAndEvidenceOfGuidance() = runBlocking {
        val phone = FakePhone()
        phone.onServe = { key++; pack = "com.google.android.apps.maps"; rows = preview; "Maps is open. Check the route there." }
        phone.onPress = { rows = guiding }
        val outcome = pilot(phone).run("Navigate me to Central Station")
        assertEquals(listOf("press Start"), phone.did)
        assertEquals(Status.DONE, outcome.status)
        assertEquals("Navigation is running in Maps.", outcome.say)
        assertFalse(outcome.usedModel)
        assertEquals(1, phone.served.size)
    }

    @Test fun mapsWelcomeNoticeNeedsTheUserEvenWithoutADialogWindow() = runBlocking {
        val notice = listOf(Row(5, Kind.TEXT, "Welcome to Google Maps Navigation"), Row(6, Kind.BUTTON, "Got it"))
        val phone = maps()
        phone.onPress = { rows = notice }
        val outcome = pilot(phone).run("Start navigation")
        assertEquals(Status.UNPROVEN, outcome.status)
        assertTrue(outcome.say.contains("prompt"))
        assertEquals(listOf("press Start"), phone.did)
        assertTrue(pilot(phone).run("Start navigation").say.contains("prompt"))
        assertEquals(listOf("press Start"), phone.did)
    }

    @Test fun onlyAnExplicitRequestUsesTheRouteView() = runBlocking {
        var routeReads = 0
        val phone = object : FakePhone(guiding, "Maps", "com.google.android.apps.maps") {
            override fun readRoute() { routeReads++; readAll() }
        }
        val pilot = pilot(phone)
        assertEquals(Status.DONE, pilot.run("Start navigation").status)
        assertEquals(1, routeReads)
        phone.onServe = { "Maps is open." }
        pilot.run("Show directions to Central Station")
        assertEquals(1, routeReads)
        phone.pack = "example.other"
        assertEquals(Status.UNPROVEN, pilot.run("Start navigation").status)
        assertEquals(1, routeReads)
    }

    @Test fun standaloneStartUsesTheCurrentRoute() = runBlocking {
        val phone = maps()
        phone.onPress = { rows = guiding }
        assertEquals(Status.DONE, pilot(phone).run("Start navigation").status)
        assertEquals(listOf("press Start"), phone.did)
        assertTrue(phone.served.isEmpty())
    }

    @Test fun unchangedPreviewDoesNotGetASecondTapOrFalseSuccess() = runBlocking {
        val phone = maps()
        val result = pilot(phone).run("Start navigation")
        assertEquals(listOf("press Start"), phone.did)
        assertEquals(Status.UNPROVEN, result.status)
        assertFalse(result.say.contains("confirm the rest"))
    }

    @Test fun directTurnByTurnDoesNotPressAnything() = runBlocking {
        for (request in listOf("I need you to navigate me to Central Station", "Navigate to Central Station",
            "Open Google Maps and navigate to Central Station", "Directions to Central Station and start navigation",
            "Can you start navigating to Central Station please")) {
            val phone = FakePhone()
            phone.onServe = { key++; pack = "com.google.android.apps.maps"; rows = guiding; "Maps is open." }
            assertEquals(request, Status.DONE, pilot(phone).run(request).status)
            assertEquals(request, "Central Station", phone.served.single().string("to"))
            assertTrue(phone.did.isEmpty())
        }
    }

    @Test fun repeatedLabelsAndChangedFieldsAreCheckedOnEveryRouteView() {
        val phone = maps()
        val guide = Guidance.read("Navigate to Central Station")!!
        val page = Seen.read(phone, phone.width, phone.height)
        val field = Row(2, Kind.FIELD, "Destination", value = "Destination: Central   Station")
        val route = page.copy(rows = listOf(preview.first(), field, start.copy(label = " Start ")))
        assertEquals(3, guide.target(route)?.id)
        assertNull(guide.target(route.copy(rows = route.rows + start.copy(id = 4))))
        assertNull(guide.target(route.copy(rows = route.rows + field.copy(id = 5))))
        assertNull(guide.target(route.copy(rows = listOf(preview.first(), field.copy(value = "Destination: West"), start))))
        assertNull(guide.target(route.copy(focus = field.id)))
        assertNull(guide.target(route.copy(partial = true)))
        assertEquals(3, guide.target(route)?.id)
    }

    @Test fun theStartButtonMustBelongToTheRequestedRoute() = runBlocking {
        for (other in listOf(preview.drop(1), preview + start.copy(id = 4),
            preview.dropLast(1) + start.copy(enabled = false), preview.dropLast(1) + start.copy(web = true),
            preview.dropLast(1) + start.copy(label = "Start a review"),
            preview.map { if (it.id == 2) it.copy(label = "Central Station East") else it })) {
            val p = maps(other)
            val guide = Guidance.read("Navigate to Central Station")!!
            assertNull(guide.target(Seen.read(p, p.width, p.height)))
        }
        for (p in listOf(FakePhone(preview), maps().apply { dialog = listOf("Confirm") },
            maps().apply { isBrowser = true })) {
            assertNotEquals(Status.DONE, pilot(p).run("Start navigation").status)
            assertTrue(p.did.isEmpty())
        }
    }

    @Test fun changedDestinationAtHighlightIsNeverPressed() = runBlocking {
        val phone = maps()
        val result = pilot(phone) { event ->
            if (event is Event.Touch) phone.replace(Row(2, Kind.TEXT, "Other station"))
        }.run("Start navigation")
        assertNotEquals(Status.DONE, result.status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun navigationDoesNotStealDirectionsOrLongerRequests() {
        for (words in listOf("Show me directions to Paris", "Driving directions to Paris",
            "How do I navigate to Rome?", "Do not navigate to Rome", "Navigate to Paris but don’t start",
            "Navigate to Leeds via York", "Navigate to Paris then call home", "Navigate to the airport avoiding tolls",
            "Navigate to Paris and send my ETA", "Take me to Wi-Fi settings", "Take me to Maps settings", "Start", "Walk to Paris tomorrow"))
            assertNull(words, Guidance.read(words))
    }

    @Test fun slowRouteCanStartBeforeTheButtonIsPressed() = runBlocking {
        val phone = maps()
        phone.onRead = { if (reads >= 2) rows = guiding }
        assertEquals(Status.DONE, pilot(phone).run("Start navigation").status)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun openingAnotherAppOrAnUnrelatedDialogNeverProvesNavigation() = runBlocking {
        val phone = FakePhone()
        phone.onServe = { key++; rows = guiding; "Maps is open." }
        val outcome = pilot(phone).run("Navigate to Central Station")
        assertEquals(Status.UNPROVEN, outcome.status)
        assertTrue(phone.did.isEmpty())
        assertEquals(1, phone.served.size)
    }


    @Test fun aPreviewCannotTurnIntoGuidanceFromTheModel() = runBlocking {
        var started = 0
        val phone = maps()
        val services = object : Services by phone, TurnByTurn {
            override suspend fun startNavigation(step: Step, screen: Screen?): Services.Reply {
                started++
                return phone.reply(step, screen)
            }
        }
        phone.onServe = { "Maps is open. Check the route there." }
        for (text in listOf("Show me directions to Central Station", "Get walking directions to Central Station")) {
            val result = Pilot(phone, services, { null }, { null }, { false }).run(text)
            assertEquals(Status.DONE, result.status)
        }
        assertEquals(0, started)
        assertTrue(phone.did.isEmpty())
        assertEquals(2, phone.served.size)
    }

    @Test fun missingStartingPointAndExistingTrip() = runBlocking {
        val noOrigin = maps(preview.map { if (it.id == 1) it.copy(label = "Choose start location") else it })
        val result = pilot(noOrigin).run("Start navigation")
        assertEquals(Status.UNPROVEN, result.status)
        assertTrue(result.say.contains("starting point"))
        assertTrue(noOrigin.did.isEmpty())
        val busy = maps(guiding)
        assertEquals(Status.UNPROVEN, pilot(busy).run("Navigate to Central Station").status)
        assertTrue(busy.served.isEmpty())
        assertTrue(busy.did.isEmpty())
    }
}
