package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class N38VaultSiteReflexTest {
    @Test fun webVaultAddressesRefuseInsteadOfNavigating() {
        for (phrase in listOf(
            "open vault.bitwarden.com",
            "go to pass.proton.me",
            "open passwords.google.com",
            "open auth.ente.io",
            "open https://www.lastpass.com/vault/"
        )) {
            val move = Reflexes.read(phrase, null, emptyList())
            assertTrue("$phrase -> $move", move is Move.Refuse)
            assertEquals(phrase, Line.Key.STAY_OUT_PASSWORDS.english, (move as Move.Refuse).words)
        }
        for (phrase in listOf("open https://support.1password.com", "open www.1password.com", "open bitwarden.com")) {
            val move = Reflexes.read(phrase, null, emptyList())
            assertEquals(phrase, "go", (move as Move.Do).steps.single().act)
        }
    }

    @Test fun nonComVaultPackagesRefuseInsteadOfBrowsing() {
        val installed = listOf(AppInfo("Enpass", "io.enpass.app"))
        for (phrase in listOf("open io.enpass.app", "open io.ente.auth", "open me.proton.android.pass", "open Io.Enpass.App")) {
            val move = Reflexes.read(phrase, null, if (phrase.endsWith("App")) installed else emptyList())
            assertTrue("$phrase -> $move", move is Move.Refuse)
        }
        val site = Reflexes.read("open net.example.org", null, emptyList())
        assertEquals("go", (site as Move.Do).steps.single().act)
    }
}
