package com.onlyterp.terppilot.ui

import org.junit.Assert.*
import org.junit.Test
import terp.core.MemoryStore
import terp.core.Settings
import terp.core.brains.ChatGptPlan
import terp.core.Settings.BrainKind.*

class SecondChoiceTest {
    private val local = Settings.All(brain = ADDRESS, address = "http://127.0.0.1:27460/v1", model = "small",
        pictures = true, sees = true)
    private val plan = Settings.Second("answer-model", true)

    @Test fun pairingRequiresAnExplicitChoiceAndStaysOnThisPrimary() {
        val settings = Settings(MemoryStore())
        settings.all = local
        assertNull(settings.all.paired())
        assertSame(local, local.brainFor(true))
        val paired = local.copy(second = plan)
        settings.all = paired
        assertEquals(paired, settings.all)
        assertSame(paired, paired.brainFor(false))
        val other = paired.brainFor(true)
        assertEquals(CHATGPT, other.brain)
        assertEquals("", other.planEffort)
        assertFalse(other.pictures || other.sees || other.planFast)
        assertEquals("", other.address)
        settings.all = paired.copy(address = "http://192.168.1.5:8080/v1")
        assertNull(settings.all.second)
        assertNull(paired.copy(brain = NONE).paired())
        assertNull(paired.copy(address = "https://example.com/v1").paired())
        assertNull(paired.usePlan("answer-model").second)
    }

    @Test fun secondModelOnSameServerUsesNoPlanAndNoPictures() {
        val paired = local.copy(second = Settings.Second("large", false))
        val other = paired.brainFor(true)
        assertEquals(ADDRESS, other.brain)
        assertEquals(local.address, other.address)
        assertEquals("large", other.model)
        assertFalse(other.pictures || other.sees)
        assertNull(local.copy(second = Settings.Second("small", false)).paired())
    }

    @Test fun differentServerKeepsPrimaryAndUsesItsOwnAddressForAnswersOnly() {
        val pick = ModelPick("https://nuc.test.ts.net/v1", "smart")
        val store = Settings(MemoryStore())
        store.all = local
        assertNull(pick.asSecond(local, listOf("stale")))
        assertNull(ModelPick(local.address, local.model).asSecond(local, listOf(local.model)))
        store.all = pick.asSecond(store.all, listOf("smart"))!!
        val saved = store.all
        assertTrue(pick.isSecond(saved))
        assertSame(saved, saved.brainFor(false))
        assertEquals(local.address, saved.address)
        val brain = saved.brainFor(true)
        assertEquals(pick.url, brain.address)
        assertEquals("smart", brain.model)
        assertEquals(ADDRESS, brain.brain)
        assertFalse(brain.pictures || brain.sees)
        assertNull(brain.second)
        assertTrue(privacyLines(saved, true, false, 34).recipients.any { it.host == "nuc.test.ts.net" })
        store.all = saved.copy(model = "changed")
        assertNull(store.all.paired())
    }

    @Test fun remoteOrCredentialBearingSecondaryAddressesAreRejected() {
        for (bad in listOf("https://example.com/v1", "http://user@nuc.local/v1",
            "http://192.168.0.2/v1?key=a", "http://pc.local/../v1")) {
            val choice = local.copy(second = Settings.Second("big", false, bad))
            assertNull(choice.paired())
            assertSame(choice, choice.brainFor(true))
        }
        assertNull(local.copy(second = plan.copy(address = "http://127.0.0.1:27461/v1")).paired())
    }

    @Test fun secondaryAfterCloudPrimaryCanUseLocalServerOrDifferentPlanModel() {
        val settings = Settings(MemoryStore())
        val fast = local.usePlan("primary-model").copy(planFast = true)
        settings.all = fast
        assertNull(fast.copy(second = Settings.Second(fast.model, true)).paired())
        assertNull(fast.copy(second = Settings.Second("stale", false)).paired())
        settings.all = fast.copy(second = plan)
        assertEquals(plan, settings.all.paired())
        assertEquals("", settings.all.brainFor(true).planEffort)
        assertFalse(settings.all.brainFor(true).planFast)
        assertTrue(settings.all.brainFor(false).planFast)
        val model = ModelPick("http://127.0.0.1:27461/v1", "my-model")
        val other = model.asSecond(settings.all, listOf(model.id))!!
        settings.all = other
        assertEquals(ADDRESS, settings.all.brainFor(true).brain)
        assertEquals("http://127.0.0.1:27461/v1", settings.all.brainFor(true).address)
        assertEquals(CHATGPT, settings.all.brainFor(false).brain)
    }

    @Test fun secondaryOptionsSurviveRestartAndNeverTuneThePrimary() {
        val memory = MemoryStore()
        val store = Settings(memory)
        val first = local.copy(handsFree = true)
        store.all = first
        store.all = first.copy(second = plan)
        val older = store.all
        assertFalse(older.brainFor(true).planFast)
        assertEquals("", older.brainFor(true).planEffort)
        assertNull(older.second!!.planLevels)
        val available = ChatGptPlan.Model(plan.model, "Other", efforts = setOf("low", "high", "xhigh"))
        val tuned = available.asSecond(older.second).copy(planFast = true, planEffort = "xhigh")
        store.all = older.copy(second = tuned)
        val after = Settings(memory).all
        assertEquals(tuned, after.paired())
        assertEquals(first, after.brainFor(false).copy(second = null))
        assertTrue(after.handsFree)
        with(after.brainFor(true)) {
            assertEquals(CHATGPT, brain)
            assertEquals("xhigh", planEffort)
            assertTrue(planFast)
            assertEquals(listOf("", "low", "high", "xhigh"), effortChoices(null, planLevels))
            assertFalse(pictures || sees)
            assertEquals("", address)
            assertNull(second)
        }
        assertEquals(tuned, available.asSecond(tuned))
        val other = ChatGptPlan.Model("different", "Another", efforts = setOf("medium"))
        assertFalse(other.asSecond(tuned).planFast)
        assertEquals("", other.asSecond(tuned).planEffort)
        val changed = ChatGptPlan.Model(plan.model, "Other", efforts = setOf("low")).asSecond(tuned)
        assertTrue(changed.planFast)
        assertEquals("", changed.planEffort)
        store.all = after.copy(second = null)
        assertFalse(memory.read("settings")!!.contains("secondFast"))
        assertFalse(memory.read("settings")!!.contains("secondLevels"))
        assertFalse(memory.read("settings")!!.contains("secondEffort"))
    }

    @Test fun twoChatGptModelsKeepDifferentOptionsAfterAnEditOrUndo() {
        val settings = Settings(MemoryStore())
        val first = local.usePlan("daily", setOf("low")).copy(planEffort = "low", planFast = true)
        settings.all = first
        settings.all = first.copy(second = plan.copy(planEffort = "high", planLevels = setOf("high", "medium")))
        val both = settings.all
        assertTrue(both.brainFor(false).planFast)
        assertFalse(both.brainFor(true).planFast)
        assertEquals("high", both.brainFor(true).planEffort)
        assertEquals("low", both.brainFor(false).planEffort)
        val tuned = both.copy(second = both.second!!.copy(planFast = true))
        assertEquals(both, tuned.back(both, tuned))
        settings.all = both.copy(model = "new")
        assertNull(settings.all.second)
    }

    @Test fun modelLevelsAreFilteredAndLocalModelsHaveNoPlanSettings() {
        val levels = ChatGptPlan.Model("fresh", "Future", efforts = setOf("alien", "none", "minimal", "high"))
        assertEquals(listOf("", "none", "minimal", "high"), effortChoices(levels))
        assertEquals(listOf(""), effortChoices(ChatGptPlan.Model("future", "Future", efforts = setOf("unknown"))))
        val settings = Settings(MemoryStore())
        settings.all = local
        settings.all = local.copy(second = Settings.Second("other", false, planFast = true, planEffort = "medium"))
        assertEquals(Settings.Second("other", false), settings.all.second)
    }

    @Test fun privacyPageNamesBothRecipientsOnlyWhenEnabled() {
        fun services(choice: Settings.All) = privacyLines(choice, true, false, 34).recipients.map { it.destination }
        assertEquals(1, services(local).size)
        val both = services(local.copy(second = plan))
        assertEquals(2, both.size)
        assertTrue("api.openai.com" in both)
        assertEquals(1, services(local.copy(second = Settings.Second("large", false))).size)
    }
}
