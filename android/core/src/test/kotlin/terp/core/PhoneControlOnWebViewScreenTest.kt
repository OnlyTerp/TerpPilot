package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Non-screen local phone controls must still run over apps whose WebView fails tree reading. */
class PhoneControlOnWebViewScreenTest {
    private class WebViewPhone : FakePhone(
        rows = emptyList(),
        app = "Home Assistant",
        pack = "io.homeassistant.companion.android",
    ) {
        var deepReads = 0
        init {
            installed = listOf(AppInfo("Home Assistant", "io.homeassistant.companion.android"))
            photo = byteArrayOf(1, 2, 3)
            onServe = { step ->
                when (step.act) {
                    "phone" -> when (step.string("act")) {
                        "pause" -> "Paused."
                        "louder" -> "Volume is at 60%."
                        "battery" -> "Battery is at 88%."
                        "screenshot" -> "Screenshot taken."
                        "volume" -> "Volume is at 50%."
                        else -> "Done."
                    }
                    "settings" -> "Opened Wi-Fi settings."
                    else -> ""
                }
            }
        }

        private var baseClosed: String? = null
        override var closed: String?
            get() = baseClosed
            set(value) { baseClosed = value }

        // Mirror Device.current(), which returns a fresh Screen wrapper whose closed flag is only set by readAll().
        override fun current(): Screen? {
            if (locked) return null
            if (baseClosed != null || front !== this) return front
            val phone = this
            return object : Screen by phone {
                private var readClosed: String? = null
                override val closed: String? get() = phone.baseClosed ?: readClosed
                override fun read() = readAll()
                override fun readAll() {
                    phone.deepReads++
                    readClosed = "I cannot check which web page is open here."
                }
            }
        }

        override fun read() {
            deepReads++
            baseClosed = "I cannot check which web page is open here."
        }
    }

    private class ModelPlanner(private val reply: String) : Brain {
        override val name = "Model"
        override val sees = false
        override val room = 9000
        override fun fresh() {}
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            reply.also(onText)
    }

    private fun pilot(phone: FakePhone, model: Brain? = null, yes: Boolean = true) =
        Pilot(phone, phone, { model }, { null }, { yes })

    @Test fun `open home assistant and pause music runs without reading the embedded webview`() = runBlocking {
        val phone = WebViewPhone()
        val out = pilot(phone).run("Open up my home assistant and pause the music")
        assertEquals(out.say, Status.DONE, out.status)
        assertEquals(listOf("open Home Assistant"), phone.did)
        assertEquals(listOf("pause"), phone.served.map { it.string("act") })
        assertEquals(0, phone.deepReads)
    }

    @Test fun `local non-screen phone and settings commands succeed over a webview app`() = runBlocking {
        for ((goal, expected, maxReads) in listOf(
            Triple("pause the music", "phone:pause", 0),
            Triple("turn the volume up", "phone:louder", 0),
            Triple("what is my battery", "phone:battery", 0),
            // Pilot probes settingHere once (catching Blocked) before opening Android Settings via metadataOnly.
            Triple("open wifi settings", "settings:", 1),
        )) {
            val phone = WebViewPhone()
            val out = pilot(phone).run(goal)
            assertEquals("$goal -> ${out.say}", Status.DONE, out.status)
            assertEquals(goal, listOf(expected), phone.served.map { "${it.act}:${it.string("act").orEmpty()}" })
            assertTrue("$goal deepReads=${phone.deepReads}", phone.deepReads <= maxReads)
        }
    }

    @Test fun `screenshot and volume target still read the screen and block on embedded webview`() = runBlocking {
        val shot = WebViewPhone()
        val shotOut = pilot(shot).run("take a screenshot")
        assertEquals(Status.FAIL, shotOut.status)
        assertTrue(shot.deepReads > 0)
        assertTrue(shot.served.isEmpty())

        val vol = WebViewPhone()
        val volOut = pilot(vol).run("set volume to 50")
        assertEquals(Status.FAIL, volOut.status)
        assertTrue(vol.deepReads > 0)
        assertTrue(vol.served.isEmpty())
    }

    @Test fun `commands still block when the foreground app is already closed`() = runBlocking {
        for (goal in listOf("pause the music", "open Home Assistant")) {
            val phone = WebViewPhone().apply { closed = "Private." }
            val out = pilot(phone).run(goal)
            assertEquals(goal, Status.FAIL, out.status)
            assertTrue(goal, phone.did.isEmpty() && phone.served.isEmpty())
            assertEquals(goal, 0, phone.deepReads)
        }
    }

    @Test fun `model-driven pause still reads the screen and blocks on embedded webview`() = runBlocking {
        val phone = WebViewPhone()
        val model = ModelPlanner("""{"do":"phone","act":"pause"}""")
        val out = pilot(phone, model).run("quiet down the track somehow")
        assertEquals(Status.FAIL, out.status)
        assertTrue(phone.deepReads > 0)
        assertTrue(phone.served.isEmpty())
    }
}
