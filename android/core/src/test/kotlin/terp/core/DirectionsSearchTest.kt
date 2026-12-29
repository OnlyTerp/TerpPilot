package terp.core

import org.junit.Assert.*
import org.junit.Test

class DirectionsSearchTest {
    private fun read(text: String) = Reflexes.read(text, null, emptyList())

    @Test fun directionsWithConstraintsMustNotBecomeAPlainSearch() {
        for (request in listOf("walking directions to Central Station in Sydney", "cycling directions to the beach in Sydney",
            "transit directions to the museum in Paris", "driving directions to a hotel in Rome",
            "directions to Central Station from the airport", "directions to Central Station tomorrow",
            "directions to Central Station by train", "directions to Central Station on foot")) {
            for (suffix in listOf("on Google Maps", "using Maps")) {
                val words = "Show me $request $suffix"
                assertNull(words, read(words))
            }
        }
    }

    @Test fun ordinaryRoutesAndPlaceSearchesStillWork() {
        assertEquals(Move.Do(listOf(Step("do" to "navigate", "to" to "Central Station", "how" to "walk"))),
            read("Show me walking directions to Central Station on Google Maps"))
        for (words in listOf("Show me directions to the museum in Paris on Google Maps",
            "Find the museum in Paris using Maps", "Show me a station on Google Maps"))
            assertEquals(words, "go", (read(words) as Move.Do).steps.single().act)
    }
}
