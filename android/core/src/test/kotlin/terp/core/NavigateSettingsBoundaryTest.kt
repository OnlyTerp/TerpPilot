package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class NavigateSettingsBoundaryTest {
    private fun read(words: String) = Reflexes.read(words, null, emptyList())
    private fun drive(place: String) =
        Move.Do(listOf(Step("do" to "navigate", "to" to place, "how" to "drive")))

    @Test fun wifiSettingsAreNotAnImplicitDestination() {
        assertNull(read("navigate to Wi-Fi settings"))
        assertNull(read("navigate me to Wi-Fi settings"))
    }

    @Test fun phoneScreensAndTimesAreNotImplicitDestinations() {
        assertNull(read("navigate to the home screen"))
        assertNull(read("navigate to 7 am"))
        assertNull(read("navigate to ten minutes"))
    }

    @Test fun settingsCanBePartOfAPlaceName() {
        assertEquals(drive("Settings Plaza"), read("navigate to Settings Plaza"))
    }

    @Test fun quotesOrExplicitMapsRequestsKeepTheLiteralDestination() {
        assertEquals(drive("Settings"), read("navigate to “Settings”"))
        assertEquals(drive("Settings"), read("navigate to Settings using Maps"))
        assertEquals(drive("Settings"), read("use Maps to navigate to Settings"))
    }

    @Test fun openStillTargetsWifiAndAmbiguousNavigationDoesNothingWithoutAModel() = runBlocking {
        assertEquals(Move.Do(listOf(Step("do" to "settings", "page" to "wifi"))), read("open Wi-Fi settings"))
        val phone = FakePhone()
        val result = Pilot(phone, phone, { null }, { null }, { false }).run("navigate to Wi-Fi settings")
        assertNotEquals(Status.DONE, result.status)
        assertTrue(phone.served.isEmpty() && phone.did.isEmpty())
    }
}
