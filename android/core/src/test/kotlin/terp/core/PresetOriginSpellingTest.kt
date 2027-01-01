package terp.core

import terp.core.brains.AddressProvider
import org.junit.Assert.*
import org.junit.Test

class PresetOriginSpellingTest {
    @Test fun equivalentHttpsOriginsKeepTheFixedProviderRules() {
        for (preset in AddressProvider.entries) {
            val uri = java.net.URI(preset.address)
            assertEquals(preset, AddressProvider.at("HTTPS://${uri.host.uppercase()}${uri.path}/"))
            assertEquals(preset, AddressProvider.at("https://${uri.host}:443${uri.path}"))
            assertNull(AddressProvider.at("https://${uri.host}:8443${uri.path}"))
            assertNull(AddressProvider.at("https://${uri.host}${uri.path.uppercase()}"))
            assertNull(AddressProvider.at(preset.address + "?other"))
            assertNull(AddressProvider.at(preset.address + "#other"))
            assertNull(AddressProvider.at("https://other@${uri.host}${uri.path}"))
        }
    }
}
