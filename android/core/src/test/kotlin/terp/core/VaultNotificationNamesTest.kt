package terp.core

import org.junit.Assert.*
import org.junit.Test

class VaultNotificationNamesTest {
    private val closed = Closed(MemoryStore())
    private val vaults = listOf("Enpass", "Keeper", "Aegis", "FreeOTP", "FreeOTP+", "andOTP", "PingID", "Ente Auth", "Zoho Vault", "Zoho OneAuth")

    private fun panel(source: String) = Seen(1, "com.android.systemui", "System UI", "Notifications", "", listOf(
        Row(1, Kind.ROW, "$source, 2m, Sign-in request, Approve it on this phone", code = "expandableNotificationRow", holds = true, box = Box(40, 100, 1040, 300)),
        Row(2, Kind.BUTTON, "Approve", code = "action0", box = Box(180, 220, 400, 280)),
        Row(3, Kind.ROW, "Messages, now, Mia, At the park", code = "expandableNotificationRow", holds = true, box = Box(40, 400, 1040, 600)),
    ), null, null, null, false, 1080, 2400)

    /** Android may leave these apps out of the installed list, so only the name on the card is known. */
    @Test fun theNotificationOfAVaultIsTakenOutWhenItsPackageIsUnknown() {
        for (name in vaults + "Bitwarden") {
            val seen = Shade.veiled(panel(name), closed) { listOf(AppInfo("Messages", "example.sms")) }
            assertEquals(name, listOf("Messages, now, Mia, At the park"), seen.rows.map { it.label })
            assertEquals(name, 1, seen.hidden)
        }
    }

    @Test fun aVaultIsKnownByItsNameInAnyCase() {
        for (name in vaults) {
            assertTrue(name, Vaults.app("", name.uppercase()))
            assertNotNull(name, Words.vaultLine(name))
            assertEquals(name, Closed.PASSWORDS_LINE, closed.coverLine(name, "", ""))
        }
    }

    @Test fun namesThatOnlyContainSuchAWordStayOpen() {
        for (name in listOf("Bookkeeper", "Score Keeper", "Keeper Goalie", "Aegis Wars", "Ping", "Ente", "Zoho Mail", "Messages")) {
            assertFalse(name, Vaults.app("", name))
            val page = panel(name)
            assertSame(name, page, Shade.veiled(page, closed) { emptyList() })
        }
    }
}
