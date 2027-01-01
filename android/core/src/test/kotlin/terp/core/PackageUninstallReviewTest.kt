package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.Deed.DELETE
import terp.core.Asked.Deed.INSTALL
import terp.core.Event.Hold.Action

class PackageUninstallReviewTest {
    private fun installer(
        pack: String = "com.android.packageinstaller",
        rows: List<Row> = listOf(
            Row(1, Kind.TEXT, "App: Sketchpad"),
            Row(2, Kind.BUTTON, "Uninstall"),
            Row(3, Kind.BUTTON, "Cancel"),
        ),
        dialog: List<String>? = listOf("Uninstall Sketchpad?", "Package: example.sketch"),
        url: String = "",
    ): FakePhone = FakePhone(rows, "Package installer", pack).apply {
        this.dialog = dialog
        this.url = url
    }

    private fun review(phone: FakePhone, id: Int = 2, act: String = "click"): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id), seen, seen.row(id))!!
    }

    @Test fun exactUninstallConfirmationIdentifiesAppAndPackageForDelete() = runBlocking {
        val phone = installer()
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; true })
        assertEquals(Status.DONE, pilot.run("press Uninstall").status)
        val h = holds.single()
        val a = requireNotNull(h.asked)
        assertTrue(a.yes)
        assertEquals(DELETE, a.deed)
        assertEquals(listOf("Sketchpad", "example.sketch"), a.things)
        assertEquals(listOf("Uninstall Sketchpad?", "Package: example.sketch"), a.says)
        assertEquals(Action.DELETE, h.action)
        assertEquals(listOf("press Uninstall"), phone.did)
    }

    @Test fun googlePackageInstallerShowsAppAndPackageAndDeclineDoesNotPress() = runBlocking {
        val phone = installer(pack = "com.google.android.packageinstaller")
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(phone, phone, { null }, { null }, { holds += it; false })
        assertEquals(Status.DECLINED, pilot.run("press Uninstall").status)
        val q = holds.single().question
        assertTrue(q, "Sketchpad" in q && "example.sketch" in q)
        assertTrue(phone.did.isEmpty())
    }

    @Test fun missingPackageTwoPackageRowsOrConflictingAppRowFailsReview() {
        val missingPackage = review(installer(dialog = listOf("Uninstall Sketchpad?")))
        assertFalse(missingPackage.yes)

        val twoPackageRows = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Sketchpad"),
                Row(2, Kind.BUTTON, "Uninstall"),
                Row(3, Kind.TEXT, "Package: example.sketch"),
                Row(4, Kind.TEXT, "Package: example.other"),
            )
        ))
        assertFalse(twoPackageRows.yes)

        val conflictingApp = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Recorder"),
                Row(2, Kind.BUTTON, "Uninstall"),
            )
        ))
        assertFalse(conflictingApp.yes)

        val labelAlone = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "Sketchpad"),
                Row(2, Kind.BUTTON, "Uninstall"),
            )
        ))
        assertFalse(labelAlone.yes)
    }

    @Test fun keepAppDataCheckboxUninstallUpdatesOrWebImitationFailsReview() {
        val keepAppData = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Sketchpad"),
                Row(2, Kind.BUTTON, "Uninstall"),
                Row(3, Kind.CHECKBOX, "Keep app data", selected = false),
            )
        ))
        assertFalse(keepAppData.yes)

        val uninstallUpdates = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Sketchpad"),
                Row(2, Kind.BUTTON, "Uninstall updates"),
            ),
            dialog = listOf("Uninstall updates?", "Package: example.sketch"),
        ))
        assertFalse(uninstallUpdates.yes)

        val webImitation = review(installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Sketchpad", web = true),
                Row(2, Kind.BUTTON, "Uninstall", web = true),
            ),
            url = "https://example.org/uninstall",
        ))
        assertFalse(webImitation.yes)

        val spoofedPack = review(installer(pack = "com.example.fakeinstaller"))
        assertFalse(spoofedPack.yes)
    }

    @Test fun refusalBlocksUninstallAndProtectedVaultAppGetsNoEligibleCard() = runBlocking {
        val phone = installer()
        val step = Step("do" to "click", "id" to 2)
        assertNotNull(Gate.ruledOut(step, phone, "never uninstall"))

        val protectedPhone = installer(
            rows = listOf(
                Row(1, Kind.TEXT, "App: Bitwarden"),
                Row(2, Kind.BUTTON, "Uninstall"),
                Row(3, Kind.BUTTON, "Cancel"),
            ),
            dialog = listOf("Uninstall Bitwarden?", "Package: com.x8bit.bitwarden"),
        )
        assertTrue(Vaults.app("com.x8bit.bitwarden", "Bitwarden"))
        val holds = mutableListOf<Event.Hold>()
        val pilot = Pilot(protectedPhone, protectedPhone, { null }, { null }, { holds += it; true })
        assertEquals(Status.FAIL, pilot.run("press Uninstall").status)
        val h = holds.single()
        val a = requireNotNull(h.asked)
        assertFalse(a.yes)
        assertEquals(Action.NONE, h.action)
        assertTrue(protectedPhone.did.isEmpty())
    }

    @Test fun installOnNamedInstallerScreenKeepsInstallDeed() {
        val phone = FakePhone(
            listOf(
                Row(1, Kind.TEXT, "Sketchpad"),
                Row(2, Kind.BUTTON, "Install"),
                Row(3, Kind.BUTTON, "Cancel"),
            ),
            "Package installer",
            "com.android.packageinstaller",
        ).apply {
            dialog = listOf("Do you want to install this app?", "Sketchpad")
        }
        val a = review(phone, id = 2)
        assertEquals(INSTALL, a.deed)
        assertTrue(a.yes)
    }
}
