package com.onlyterp.terppilot.ui

import java.net.InetAddress
import org.junit.Assert.*
import org.junit.Test

class NearbyTest {
    @Test fun speechAnnouncementsAreSeparateFromBrainAndPrinterServices() {
        val ip = InetAddress.getByName("192.168.1.23")
        fun offer(type: String, name: String = "Computer", vararg txt: Pair<String, String>) =
            suggestedSpeech(ip, 9080, type, name, txt.toMap())
        assertEquals(Advertised("Office Whisper", "http://192.168.1.23:9080/v1"),
            offer("_whisper._tcp.", "Office Whisper", "path" to "/v1", "api" to "openai", "capability" to "transcription"))
        assertEquals("https://192.168.1.23:9080/speech/v1/audio/transcriptions",
            offer("_https._tcp", "Computer", "PATH" to "/speech/v1/audio/transcriptions/")?.url)
        assertEquals("http://192.168.1.23:9080/inference", offer("_whisper-cpp._tcp")?.url)
        assertEquals("https://192.168.1.23:9080/v1", offer("_http._tcp", "Parakeet", "TLS" to "1")?.url)
        assertNull(offer("_http._tcp", "Printer"))
        assertNull(offer("_openai._tcp", "Chat"))
        assertNull(offer("_ollama._tcp", "Whisper"))
        assertNull(offer("_stt._tcp", "Speech", "protocol" to "wyoming"))
        assertNull(offer("_whisper._tcp", "Wrong", "capability" to "tts"))
        assertNull(suggestedServer(ip, 9080, "_whisper._tcp"))
        assertEquals(speechGroups.flatten().size, speechGroups.flatten().distinct().size)
    }

    @Test fun speechDiscoveryNeverTakesARemoteHostOrSecretsFromTxt() {
        fun offer(host: String, port: Int, path: String) = suggestedSpeech(InetAddress.getByName(host),
            port, "_whisper._tcp", "Speaker\nspoof", mapOf("path" to path, "host" to "elsewhere.example"))
        for (path in listOf("//elsewhere.example/v1", "/../v1", "/v1?token=x", "/v1#fragment", "https://elsewhere.example/v1"))
            assertNull(offer("10.1.2.3", 8080, path))
        for (host in listOf("127.0.0.1", "169.254.1.1", "203.0.113.1", "224.0.0.251", "::1", "fe80::1"))
            assertNull(offer(host, 9080, "/v1"))
        assertEquals(Advertised("", "http://10.1.2.3:9080/v1"), offer("10.1.2.3", 9080, "/v1"))
        assertNull(offer("10.1.2.3", 0, "/v1"))
        assertTrue(offer("fd01::2", 9080, "/v1")!!.url.endsWith("]:9080/v1"))
    }

    @Test fun speechShortcutsLeaveExplicitUrlsAlone() {
        assertTrue(speechPresets("office.local").any { it.second == "http://office.local:8000/v1" })
        assertFalse(speechPresets("office.local").any { it.second.endsWith(":9080/v1") })
        assertTrue(speechPresets("192.168.1.23").any { it.second.endsWith(":8080/inference") })
        for (bad in listOf("example.com", "office.local:9000", "http://office.local/api", "https://office.local"))
            assertTrue(speechPresets(bad).isEmpty())
    }

    @Test fun onlyModelServicesBecomeSuggestions() {
        val ip = InetAddress.getByName("192.168.1.23")
        fun suggest(type: String, name: String = "", vararg txt: Pair<String, String>) =
            suggestedServer(ip, 8555, type, name, txt.toMap())
        assertNull(suggest("_http._tcp", "Inkjet printer"))
        assertNull(suggest("_https._tcp", "Weather", "path" to "/v1"))
        assertNull(suggest("_printer._tcp", "LM Studio"))
        assertEquals("http://192.168.1.23:8555/v1", suggest("_http._tcp.", "LM Studio (Desktop)"))
        assertEquals("https://192.168.1.23:8555/ml/v1", suggest("_https._tcp", "Desktop", "API" to "OpenAI",
            "path" to "/ml/v1/models"))
        assertEquals("http://192.168.1.23:8555/api", suggest("_openwebui._tcp"))
        assertEquals("https://192.168.1.23:8555/v1", suggest("_llama-cpp._tcp", "PC", "tls" to "true"))
        for (path in listOf("//example.org/v1", "/../../v1", "/secret?token=x", "https://user@other/v1"))
            assertEquals("http://192.168.1.23:8555/v1", suggest("_ollama._tcp", "PC", "path" to path))
        assertEquals(serviceGroups.flatten().size, serviceGroups.flatten().distinct().size)
    }

    @Test fun localPresetsDoNotOverridePortsOrChangeFullAddresses() {
        assertTrue("http://192.168.20.2:11434/v1" in hostPresets("192.168.20.2").map { it.second })
        assertTrue("http://desktop.local:1234/v1" in hostPresets("http://desktop.local/").map { it.second })
        assertTrue("http://[fd01::3]:3000/api" in hostPresets("[fd01::3]").map { it.second })
        for (invalid in listOf("", "https://pc.local", "http://pc.local:1234/v1", "pc.local:8080", "public.example",
            "user@pc.local", "127.1", "pc.local?a=b", "10.0.0.2/api", "192.168.0.1:"))
            assertTrue(invalid, hostPresets(invalid).isEmpty())
    }

    @Test fun suggestionsUsePrivateAddressesAndAdvertisedPorts() {
        fun url(ip: String, port: Int) = suggestedServer(InetAddress.getByName(ip), port)
        assertEquals("http://192.168.2.7:11434/v1", url("192.168.2.7", 11434))
        assertEquals("http://10.1.2.3:8177/v1", url("10.1.2.3", 8177))
        assertTrue(url("fd01::3", 1234)!!.endsWith("]:1234/v1"))
        assertNull(suggestedServer(null, 11434))
        for (port in listOf(-1, 0, 65536)) assertNull(url("172.16.1.2", port))
        for (invalid in listOf("127.0.0.1", "169.254.1.2", "203.0.113.2", "224.0.0.251", "::1", "fe80::1", "2001:db8::1"))
            assertNull(invalid, url(invalid, 1234))
    }
}
