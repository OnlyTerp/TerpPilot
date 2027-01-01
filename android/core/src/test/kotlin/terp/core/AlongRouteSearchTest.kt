package terp.core

import org.junit.Assert.*
import org.junit.Test

class AlongRouteSearchTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())
    private fun search(query: String) =
        Move.Do(listOf(Step("do" to "go", "url" to "https://www.google.com/maps/search/?api=1&query=$query")))

    @Test fun aSearchAlongARouteGoesToThePlanner() {
        for (phrase in listOf("Find a petrol station on the way to Byron Bay in Maps",
            "Find fast chargers from Brisbane to Sydney using Maps",
            "Find petrol stations along the route to Sydney on Google Maps",
            "Find a CCS2 charger with at least 150 kW on Google Maps",
            "Show me the route to Sydney avoiding tolls on Google Maps",
            "Show me EV chargers along the route on the map")) {
            assertNull(phrase, read(phrase))
        }
    }

    @Test fun otherWordsForARouteOrAMinimumGoToThePlannerToo() {
        for (phrase in listOf("Find coffee en route on Google Maps", "Locate a rest area along our route in Maps",
            "Show me the fastest way to Sydney on the map", "Show me the directions to the museum in Paris on Google Maps",
            "Find chargers with over 100 kW in Maps", "Find chargers with more than 4 bays using Maps")) {
            assertNull(phrase, read(phrase))
        }
    }

    @Test fun ordinaryPlaceSearchesStayLocal() {
        for ((phrase, query) in listOf("Find Central Station in Maps" to "Central+Station",
            "Show me Paris on the map" to "Paris",
            "Find the museum in Paris on Google Maps" to "the+museum+in+Paris",
            "Find the cheapest diesel near me in Maps" to "the+cheapest+diesel+near+me",
            "Find petrol stations near Byron Bay in Maps" to "petrol+stations+near+Byron+Bay",
            "Find a cafe with parking in Maps" to "a+cafe+with+parking",
            "Find diners along Route 66 in Maps" to "diners+along+Route+66",
            "Find Stairway to Heaven in Maps" to "Stairway+to+Heaven",
            "Show me directions to the museum in Paris on Google Maps" to "directions+to+the+museum+in+Paris")) {
            assertEquals(phrase, search(query), read(phrase))
        }
    }

    @Test fun quotedNamesStayLiteral() {
        for (phrase in listOf("Find \"Cafe on the Way\" in Maps", "Find “Cafe on the Way” in Maps", "Find 'Cafe on the Way' in Maps")) {
            assertEquals(phrase, search("Cafe+on+the+Way"), read(phrase))
        }
        assertNull(read("Find From Here to There Books in Maps"))
        assertEquals(search("From+Here+to+There+Books"), read("Find \"From Here to There Books\" in Maps"))
        assertEquals(search("The+Way+to+Go"), read("Find \"The Way to Go\" in Maps"))
    }
}
