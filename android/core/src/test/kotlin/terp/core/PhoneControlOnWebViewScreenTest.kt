package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Non-screen local phone controls must still run over apps whose WebView fails tree reading. */
class PhoneControlOnWebViewScreenTest {
    private class WebViewPhone(
        initialApp: String = "Home Assistant",
        initialPack: String = "io.homeassistant.companion.android",
        private val browserMode: Boolean = false,
        private val webBlockedOnRead: Boolean = true,
    ) : FakePhone(
        rows = emptyList(),
        app = initialApp,
        pack = initialPack,
    ) {
        var deepReads = 0
        init {
            isBrowser = browserMode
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
                override val embeddedWebBlocked: Boolean
                    get() = webBlockedOnRead && !phone.browserMode && readClosed == "I cannot check which web page is open here."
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

    private class LaunchToWebViewPhone : FakePhone(
        rows = listOf(Row(1, Kind.TEXT, "Launcher ready")),
        app = "Launcher",
        pack = "com.example.launcher",
    ) {
        var deepReads = 0
        init {
            installed = listOf(AppInfo("Home Assistant", "io.homeassistant.companion.android"))
            onServe = { step ->
                if (step.act == "phone" && step.string("act") == "pause") "Paused." else "Done."
            }
        }
        override suspend fun open(app: String): Screen {
            did += "open $app"
            val ha = object : Screen {
                override val app = "Home Assistant"
                override val pack = "io.homeassistant.companion.android"
                override val title = "Secret Dashboard Title"
                override val url = "https://ha.local/secret"
                override val isBrowser = false
                override val key = 99
                override val rows = emptyList<Row>()
                override var closed: String? = null
                override val embeddedWebBlocked: Boolean
                    get() = closed == "I cannot check which web page is open here."
                override fun read() = readAll()
                override fun readAll() {
                    deepReads++
                    closed = "I cannot check which web page is open here."
                }
                override fun press(row: Row) {}
                override fun hold(row: Row) {}
                override fun set(row: Row, value: String, add: Boolean) {}
                override fun type(text: String) {}
                override fun scroll(way: Way, row: Row?) {}
                override fun key(key: PhoneKey) {}
                override fun tap(x: Int, y: Int, long: Boolean) {}
                override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) {}
            }
            front = ha
            return ha
        }
        override fun current(): Screen? {
            if (locked) return null
            if (front !== this) {
                val ha = front!!
                return object : Screen by ha {
                    private var readClosed: String? = null
                    override val closed: String? get() = readClosed
                    override val embeddedWebBlocked: Boolean
                        get() = readClosed == "I cannot check which web page is open here."
                    override fun read() = readAll()
                    override fun readAll() {
                        deepReads++
                        readClosed = "I cannot check which web page is open here."
                    }
                }
            }
            return this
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

    @Test fun `multi-turn open home assistant then pause music succeeds without leaking webview screen`() = runBlocking {
        val phone = LaunchToWebViewPhone()
        val seenPrompts = mutableListOf<String>()
        var turn = 0
        val model = object : Brain {
            override val name = "Model"
            override val sees = false
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                seenPrompts += text
                val reply = when (turn++) {
                    0 -> """{"do":"open","app":"Home Assistant"}"""
                    else -> """{"do":"phone","act":"pause"}{"do":"done","say":"Paused."}"""
                }
                return reply.also(onText)
            }
        }
        val out = pilot(phone, model).run("open it up and pause the music")
        assertEquals(out.say, Status.DONE, out.status)
        assertEquals(listOf("open Home Assistant"), phone.did)
        assertEquals(listOf("pause"), phone.served.map { it.string("act") })
        assertTrue("Second turn must report unreadable screen", seenPrompts.getOrNull(1)?.contains("No readable screen") == true)
        assertTrue("Zero Home Assistant title leaked", seenPrompts.none { it.contains("Secret Dashboard Title") || it.contains("ha.local/secret") })
    }

    @Test fun `model-driven pause over embedded webview succeeds with metadataOnly`() = runBlocking {
        val phone = WebViewPhone()
        val model = ModelPlanner("""{"do":"phone","act":"pause"}{"do":"done","say":"Paused."}""")
        val out = pilot(phone, model).run("pause the music after checking")
        assertEquals(out.say, Status.DONE, out.status)
        assertTrue("Expected model path to run", out.usedModel)
        assertEquals(listOf("pause"), phone.served.map { it.string("act") })
    }

    @Test fun `private apps, browsers without address bar, and click or see over embedded webview still block`() = runBlocking {
        var calls = 0
        val neverCall = object : Brain {
            override val name = "Model"
            override val sees = false
            override val room = 9000
            override fun fresh() {}
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
                calls++
                return """{"do":"phone","act":"pause"}""".also(onText)
            }
        }
        val priv = WebViewPhone().apply { closed = "Private." }
        assertEquals(Status.FAIL, pilot(priv, neverCall).run("open it up and pause the music").status)
        assertEquals(0, calls)

        val browser = WebViewPhone(initialApp = "Chrome", initialPack = "com.android.chrome", browserMode = true)
        val browserModel = ModelPlanner("""{"do":"phone","act":"pause"}""")
        assertEquals(Status.FAIL, pilot(browser, browserModel).run("open it up and pause the music").status)
        assertTrue(browser.served.isEmpty())

        val clickWeb = WebViewPhone()
        val clickModel = ModelPlanner("""{"do":"click","id":1}""")
        assertEquals(Status.FAIL, pilot(clickWeb, clickModel).run("press that button on home assistant").status)

        val seeWeb = WebViewPhone()
        val seeModel = ModelPlanner("""{"do":"see"}""")
        assertEquals(Status.FAIL, pilot(seeWeb, seeModel).run("look at what is on home assistant").status)
    }
}
