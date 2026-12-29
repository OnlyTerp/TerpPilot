package terp.core

import org.junit.Assert.*
import org.junit.Test

class MapTravelModeTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())
    private fun route(place: String, how: String) =
        Move.Do(listOf(Step("do" to "navigate", "to" to place, "how" to how)))

    @Test fun mapsPrefixDoesNotReplaceTheTravelVerb() {
        assertEquals(route("Central Station", "walk"), read("Use Google Maps to walk to Central Station"))
        assertEquals(route("City Hall", "bike"), read("Use Maps to cycle to City Hall"))
        assertEquals(route("City Hall", "bike"), read("Use Maps to bike to City Hall"))
        assertEquals(route("City Hall", "drive"), read("Drive to City Hall"))
    }

    @Test fun directionsHomeKeepTheRequestedMode() {
        assertEquals(route("home", "bike"), read("Show me cycling directions home on Google Maps"))
        assertEquals(route("home", "transit"), read("Give me transit directions home"))
        assertEquals(route("home", "walk"), read("Get me walking directions home"))
    }

    @Test fun mapsPrefixAlsoWorksWithDirectionsHome() {
        assertEquals(route("home", "walk"), read("Use Maps to give me walking directions home"))
        assertEquals(route("home", "bike"), read("Use Google Maps to get cycling directions home"))
        assertNull(read("Use Maps to get cycling directions home via the station"))
    }

    @Test fun mapsPrefixDoesNotTurnAModeIntoPartOfAnAddress() {
        for (tail in listOf("walking directions", "bike mode", "bicycle route")) {
            val goal = "Use Maps to navigate to Central Station $tail"
            assertNull(goal, read(goal))
        }
        for (name in listOf("Sunset Drive", "River Walk"))
            assertEquals(route(name, "drive"), read("Use Maps to navigate to $name"))
        assertEquals(route("Bike Route", "walk"), read("Use Maps to walk to 'Bike Route'"))
    }

    @Test fun unsupportedTravelOptionsDoNotBecomeDrivingDestinations() {
        for (tail in listOf("walking route", "cycling mode", "riding a bike", "taking a bike")) {
            val goal = "Navigate to Central Station $tail"
            assertNull(goal, read(goal))
        }
        assertEquals(route("Walking Route", "drive"), read("Navigate to \"Walking Route\""))
        assertNull(read("Walking directions home via the station"))
    }
}
