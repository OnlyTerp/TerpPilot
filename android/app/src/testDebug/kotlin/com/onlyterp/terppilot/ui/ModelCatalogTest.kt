package com.onlyterp.terppilot.ui

import java.net.InetAddress
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.MemoryStore
import terp.core.Settings

class ModelCatalogTest {
    private val firstUrl = "http://127.0.0.1:27460/v1"
    private val otherUrl = "http://127.0.0.1:27461/v1"
    private val firstId = "local:small"

    @Test fun checkDesktopCatalogsAndKeepOnlyRealModels() = runBlocking {
        val seen = mutableListOf<String>()
        assertEquals(listOf("team_answer_v2", "another:latest"), catalogModels(otherUrl) { url ->
            seen += url
            listOf("team_answer_v2", "another:latest", "team_answer_v2", "bad\nok", "evil\u202e", " \t", "x".repeat(201))
        })
        assertEquals(listOf("http://127.0.0.1:27461/v1"), seen)
        assertEquals(listOf("another"), catalogModels(firstUrl) { listOf("another") })
        assertTrue(catalogModels(otherUrl) { throw java.io.IOException() }.isEmpty())
        try {
            catalogModels(otherUrl) { throw CancellationException() }
            fail("Cancellation must leave the screen")
        } catch (_: CancellationException) { }
        Unit
    }

    @Test fun aNewInstallHasNoAssumedServersAndAnySavedPortWorks() = runBlocking {
        val store = MemoryStore()
        assertTrue(catalogAddresses(Settings.All(), savedServers(store)).isEmpty())
        pinServer(store, firstUrl, true)
        val models = catalogAddresses(Settings.All(), savedServers(store))
        assertEquals(listOf(firstUrl), models)
        val id = "team/another.model-v2:small"
        val pick = ModelPick(models.single(), id)
        assertNull(pick.verified(Settings.All(), emptyList()))
        val selected = pick.verified(Settings.All(), catalogModels(firstUrl) { listOf(id) })!!
        assertEquals(id, selected.model)
        pinServer(store, firstUrl, false)
        assertTrue(savedServers(store).isEmpty())
        assertEquals(listOf(firstUrl), catalogAddresses(selected, emptyList()))
        val both = ModelPick(otherUrl, id).asSecond(selected, listOf(id))!!
        assertEquals(listOf(firstUrl, otherUrl), catalogAddresses(both, listOf(firstUrl)))
        assertTrue(catalogAddresses(Settings.All(address = firstUrl), emptyList()).isEmpty())
    }

    @Test fun serverSourcesAndCommonPaths() {
        assertEquals(Source.LOOPBACK, modelSource(otherUrl))
        assertEquals(Source.LAN, modelSource("http://nuc.local:8080/v1"))
        assertEquals(Source.TAILSCALE, modelSource("http://100.64.0.1:8080/v1"))
        assertEquals(Source.TAILSCALE, modelSource("http://100.127.255.241:8080/v1"))
        assertEquals(Source.TAILSCALE, modelSource("https://pc.sample.ts.net/v1"))
        assertEquals(Source.TAILSCALE, modelSource("http://[fd7a:115c:a1e0::2]:8080/v1"))
        assertEquals("http://10.0.0.2:8080/v1", catalogAddress("http://10.0.0.2:8080/"))
        assertEquals("https://nuc.net.ts.net/api", catalogAddress("https://nuc.net.ts.net/api/"))
        assertNull(catalogAddress("http://100.128.0.1:8080/v1"))
        assertNull(catalogAddress("http://100.63.0.1:8080/v1"))
    }

    @Test fun untrustedNamesAndUrlsDoNotMakeRequests() = runBlocking {
        for (url in listOf("https://example.org/v1", "https://bad.ts.net.example.org",
            "http://me@pc.local:27461/v1", "http://10.0.0.1:1111/v1?key=me", "http://192.168.1.2/../v1",
            "http://169.254.4.1/v1", "https://100.70.2.2/api#key", "http://10.0.0.3/v1%0a")) {
            assertTrue(catalogModels(url) { fail(url); emptyList() }.isEmpty())
        }
    }

    @Test fun savedLanAndTailscaleServersAreExplicitBoundedAndRemovable() {
        val store = MemoryStore()
        val ts = "https://nuc.example.ts.net/v1"
        val lan = "http://10.0.0.8:11434/v1"
        for (url in listOf(ts, lan, "$ts/", "$ts?key=hi", "https://example.org/v1")) pinServer(store, url, true)
        assertEquals(listOf(ts, lan), savedServers(store))
        assertEquals("$ts\n$lan", store.read(catalogFile))
        pinServer(store, ts, false)
        assertEquals(listOf(lan), savedServers(store))
        pinServer(store, lan, false)
        assertNull(store.read(catalogFile))
        for (i in 1..25) pinServer(store, "http://10.1.2.$i:8080/v1", true)
        assertEquals(maxSavedServers, savedServers(store).size)
    }

    @Test fun cannotSwitchToAStaleModelAndNeverInheritPictures() {
        val before = Settings.All(brain = Settings.BrainKind.ADDRESS, address = firstUrl,
            model = firstId, sees = true, pictures = true)
        val other = ModelPick(otherUrl, "team_answer_v2")
        assertFalse(other.selected(before))
        assertNull(other.verified(before, listOf(firstId)))
        val next = other.verified(before, listOf("team_answer_v2"))!!
        assertEquals(otherUrl, next.address)
        assertTrue(other.selected(next))
        assertFalse(next.sees || next.pictures)
        assertNull(next.second)
        assertSame(before, ModelPick(firstUrl, firstId).verified(before, listOf(firstId)))
    }

    @Test fun announcementSeparatesAnOpenAiSpeechServiceFromAnUnnamedCatalog() {
        val ip = InetAddress.getByName("192.168.4.19")
        assertNull(suggestedServer(ip, 9080, "_openai._tcp", "NUC Whisper",
            mapOf("api" to "openai", "capability" to "transcription")))
        assertNull(suggestedServer(ip, 27461, "_http._tcp", "Personal web page"))
        assertEquals("http://192.168.4.19:13579/v1",
            suggestedServer(ip, 13579, "_http._tcp", "My computer", mapOf("capability" to "chat")))
        assertEquals("http://192.168.4.19:27461/v1",
            suggestedServer(ip, 27461, "_http._tcp", "Model service", mapOf("path" to "/v1/models")))
    }
}
