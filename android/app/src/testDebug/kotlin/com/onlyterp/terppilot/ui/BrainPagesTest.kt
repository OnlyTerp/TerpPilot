package com.onlyterp.terppilot.ui

import com.onlyterp.terppilot.RememberAnswer
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.voice.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.*
import terp.core.Settings.BrainKind.*
import terp.core.brains.AddressProvider
import java.util.Locale

class BrainPagesTest {
    private val previous = Settings.All(brain = ADDRESS, address = "https://example.com/v1", model = "first", sees = true, pictures = true)

    @Test fun planIsSeparateFromApiKeys() {
        val choice = previous.usePlan("chosen")
        assertEquals(CHATGPT, choice.brain)
        assertEquals(Page.Thinking, choice.brainPage)
        assertEquals(Pick.CHATGPT, Pick.of(choice))
        assertFalse(choice.sees || choice.pictures)
        val stored = object : Keys {
            override fun get(name: String) = if (name.startsWith("address:")) "an API key" else null
            override fun set(name: String, key: String?) = fail("must not write keys")
        }
        assertTrue(lacksKey(choice, stored))
        val lines = privacyLines(choice, connected = true, microphone = false, api = 37)
        assertEquals("api.openai.com", lines.brain?.destination)
        assertFalse(lines.recipients.any { it.destination == "example.com" })
    }

    @Test fun loginChoosesAnAvailableModelWithoutAnotherPicker() {
        val first = terp.core.brains.ChatGptPlan.Model("new-family", "First")
        val account = terp.core.brains.ChatGptPlan.Model("account-choice", "My model", suggested = true, efforts = setOf("medium", "high"))
        val all = listOf(first, account)
        val picked = previous.afterLogin(all)
        assertEquals(CHATGPT, picked.brain)
        assertEquals(account.id, picked.model)
        assertEquals("", picked.planEffort)
        assertFalse(picked.planFast)
        assertEquals(listOf("", "medium", "high"), effortChoices(account))
        assertEquals(listOf("", "low", "medium"), effortChoices(first))
        val custom = previous.usePlan(first.id).copy(planEffort = "low", planFast = true)
        assertEquals(custom, custom.afterLogin(all))
        assertEquals(picked, custom.afterLogin(listOf(account)))
        assertEquals(first.id, previous.afterLogin(listOf(first)).model)
    }

    @Test fun localChoiceMustMatchTheServerAndNeverInheritsPictures() {
        val pick = ModelPick("http://127.0.0.1:45678/v1", "example:model")
        assertNull(pick.verified(previous, listOf("other")))
        val next = pick.verified(previous, listOf(pick.id))!!
        assertEquals(ADDRESS, next.brain)
        assertEquals(pick.url, next.address)
        assertEquals(pick.id, next.model)
        assertFalse(next.pictures || next.sees)
    }

    @Test fun loopbackFailuresDoNotBlameWifi() {
        val lan = connectionFailure("http://192.168.1.20:8080/v1")
        val remote = connectionFailure("https://example.com/v1")
        assertEquals(S.brain_local_error, lan)
        assertEquals(S.brain_net_error, remote)
        assertEquals(S.brain_http, httpWarning("http://pc.local:45678/v1"))
        for (url in listOf("http://127.0.0.1:45678/v1", "http://127.10.0.2", "http://LOCALHOST:5555",
            "http://[::1]/v1", "https://[0:0:0:0:0:0:0:1]/v1")) {
            assertEquals(url, S.brain_loopback_error, connectionFailure(url))
            assertEquals(url, S.brain_loopback_http, httpWarning(url))
        }
        assertEquals(lan, connectionFailure("https://host.example.ts.net/v1"))
        assertEquals(remote, connectionFailure("https://localhost.example.org/v1"))
    }

    @Test fun destinations() {
        for (address in listOf("http://localhost:1234", "http://[::1]/v1", "HTTP://127.0.0.1", "https://example.com/v1")) assertTrue(address, keyAllowed(address))
        for (address in listOf("http://localhost.example.com", "http://192.168.1.20", "http://127.1", "http://127.0.0.999", "http://example.com",
            "https://example.com?token=x", "https://a@example.com", "http://[fd00::1]", "http://example.local", "https://example.com:0")) assertFalse(address, keyAllowed(address))
        assertTrue(localAddress("https://192.168.1.20/v1"))
        assertFalse(localAddress("https://example.com/v1"))
        assertNotEquals(previous.addressKey(), previous.copy(address = "https://example.com/v2").addressKey())
        assertEquals(Page.Server, previous.brainPage)
        for (item in AddressProvider.entries) assertEquals(Page.Provider, previous.copy(address = item.address).brainPage)
        assertEquals(Page.Claude, previous.copy(brain = ANTHROPIC).brainPage)
        assertNull(previous.copy(brain = NONE).brainPage)
    }

    @Test fun picturesAndSetup() {
        assertEquals(previous, previous.candidate(false, previous.address + " ", " first ", true))
        assertFalse(previous.candidate(false, previous.address, "second", true).pictures)
        assertFalse(previous.candidate(false, previous.address, "first", false).pictures)
        assertFalse(previous.candidate(false, "https://example.com/v2", "first", true).pictures)
        val next = previous.candidate(true, "", "first", true)
        assertFalse(next.pictures)
        assertFalse(next.welcomed)
        assertEquals(previous.address, next.address)
        assertTrue(next.sees)
        assertFalse(previous.copy(pictures = false).candidate(false, previous.address, "first", true).pictures)
    }

    @Test fun onlyTheVerifiedChoiceCanReplaceTheCurrentBrain() {
        val next = previous.candidate(false, "https://example.com/v2", "second", false)
        fun activate(list: List<String>?, model: String = "second", sees: Boolean = false) =
            if (next.confirmed(list, model, sees)) next else previous
        assertSame(previous, activate(null))
        assertSame(previous, activate(emptyList()))
        assertSame(previous, activate(listOf("first")))
        assertSame(previous, activate(listOf("second"), "changed"))
        assertSame(previous, activate(listOf("second"), sees = true))
        assertSame(next, activate(listOf("second")))
    }

    @Test fun failedWriteLeavesBrainAndKeyAlone() {
        val store = MemoryStore()
        Settings(store).all = previous
        val settings = Settings(object : Store by store {
            override fun write(name: String, text: String) { throw Trouble("full") }
        })
        val keys = object : Keys {
            var current: String? = "before"
            override fun get(name: String) = current
            override fun set(name: String, key: String?) { current = key }
        }
        val next = previous.copy(model = "second")
        assertThrows(Trouble::class.java) { saveBrain(settings, keys, next, previous.addressKey(), "after") }
        assertEquals(previous, settings.all)
        assertEquals("before", keys.current)
        saveBrain(Settings(store), keys, next, previous.addressKey(), "after")
        assertEquals(next, settings.all)
        assertEquals("after", keys.current)
    }

    @Test fun answerRecordsSuccessAndFailureOnly() = runBlocking {
        val events = mutableListOf<Boolean>()
        val brain = RememberAnswer(object : Brain {
            override val name = "first"
            override val room = 100
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = when (text) {
                "stop" -> throw CancellationException()
                "down" -> throw Down("unavailable")
                "refused" -> throw Down(Line(Line.Key.BRAIN_REFUSED))
                "away" -> throw Down(Line(Line.Key.BRAIN_TIMEOUT))
                else -> "answer"
            }
        }) { events.add(it) }
        assertEquals("answer", brain.ask("question"))
        try { brain.ask("down"); fail() } catch (_: Down) {}
        try { brain.ask("stop"); fail() } catch (_: CancellationException) {}
        try { brain.ask("refused"); fail() } catch (_: Down) {}
        try { brain.ask("away"); fail() } catch (_: Down) {}
        assertEquals("a refusal is an answer", listOf(true, false, true, false), events)
    }

    @Test fun speechChoicesAreIndependent() {
        val hearing = previous.speechServer(true, " http://192.168.1.20 ")
        assertFalse(hearing.nearEars)
        assertTrue(useServer(hearing))
        assertTrue(previous.speechServer(true, "").nearEars)
        assertTrue(previous.speechServer(false, "https://example.com").nearEars)
        assertFalse(useServer(hearing.speechServer(true, "")))
        val speaking = hearing.speechServer(false, " https://example.com ")
        assertEquals("https://example.com", speaking.voiceAddress)
        assertEquals(hearing, speaking.speechServer(false, ""))
        assertTrue(useServer(speaking.copy(nearEars = false)))
        assertNull(Voices(listOf(Offline("one", Locale.ENGLISH)), "missing").chosen)
        assertEquals("one", Voices(listOf(Offline("one", Locale.ENGLISH)), "one").chosen?.id)
        fun check(language: String, local: Boolean) = speechPacks(language, local, listOf("en-AU"), listOf("fr"), listOf("de"), listOf("fi")).state
        assertEquals(Pack.READY, check("en", true))
        assertEquals(Pack.PENDING, check("fr", true))
        assertEquals(Pack.DOWNLOAD, check("de", true))
        assertEquals(Pack.UNAVAILABLE, check("fi", true))
        assertEquals(Pack.READY, check("fi", false))
    }
}
