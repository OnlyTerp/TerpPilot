package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SpokenStreetAddressTest {
    @Test fun navigationKeepsTheStreetAbbreviationAndCity() {
        assertEquals(
            Step("do" to "navigate", "to" to "123 Main St., Austin", "how" to "drive"),
            ReflexApps.read("navigate to 123 Main St., Austin")
        )
    }

    @Test fun drivingKeepsTheAbbreviatedDirection() {
        assertEquals(
            Step("do" to "navigate", "to" to "450 W. Oak Ave, Denver", "how" to "drive"),
            ReflexApps.read("drive to 450 W. Oak Ave, Denver")
        )
    }

    @Test fun mapsEncodesTheWholeAddress() {
        assertEquals(
            Step("do" to "go", "url" to "https://www.google.com/maps/search/?api=1&query=100+N.+State+St.%2C+Chicago"),
            ReflexApps.read("show 100 N. State St., Chicago on Maps")
        )
    }

    @Test fun aSecondStopIsNotACity() {
        assertNull(ReflexApps.read("navigate to 123 Main St, then Costco"))
    }

    @Test fun aRouteOptionIsNotACity() {
        assertNull(ReflexApps.read("navigate to 123 Main St, avoid tolls"))
    }

    @Test fun aSentenceBreakIsNotAnAbbreviation() {
        assertNull(ReflexApps.read("navigate to foo. bar baz"))
    }
}
