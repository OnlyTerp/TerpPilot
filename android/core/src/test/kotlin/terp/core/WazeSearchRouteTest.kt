package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WazeSearchRouteTest {
    @Test fun searchWazeWithoutStartingNavigation() {
        assertEquals("https://waze.com/ul?q=Costco", ReflexPlaces.search("search Waze for Costco"))
    }

    @Test fun lookUpOnWaze() {
        assertEquals("https://waze.com/ul?q=EV+chargers", ReflexPlaces.search("look up EV chargers on Waze"))
    }

    @Test fun explicitPlaceSearchKeepsWaze() {
        val step = Step("do" to "go", "url" to "https://waze.com/ul?q=Costco")
        for (verb in listOf("show", "find", "locate")) {
            for (via in listOf("on", "in", "with", "using")) {
                val request = "$verb Costco $via Waze"
                assertEquals(request, step, ReflexApps.read(request))
            }
        }
    }

    @Test fun identifyOnlyTheWazeSearchRoute() {
        assertEquals("Waze", ReflexApps.searchApp("https://waze.com/ul?q=Costco"))
        assertNull(ReflexApps.searchApp("http://waze.com/ul?q=Costco"))
        assertNull(ReflexApps.searchApp("https://waze.com.example.org/ul?q=Costco"))
        assertNull(ReflexApps.searchApp("https://waze.com/ul?q=Costco&navigate=yes"))
    }

    @Test fun wazeNavigationDoesNotFallBackToMaps() {
        assertNull(ReflexApps.read("navigate to Costco using Waze"))
        assertNull(ReflexApps.read("navigate to Costco on Waze"))
    }

    @Test fun onlyQuotedQueriesMayContainCommasOrClauses() {
        assertEquals("https://waze.com/ul?q=123+Main+St%2C+Austin",
            ReflexPlaces.search("search Waze for \"123 Main St, Austin\""))
        assertNull(ReflexPlaces.search("search Waze for 123 Main St, Austin"))
        assertNull(ReflexPlaces.search("search Waze for Costco then open Maps"))
        assertNull(ReflexApps.read("find Costco from home on Waze"))
    }
}
