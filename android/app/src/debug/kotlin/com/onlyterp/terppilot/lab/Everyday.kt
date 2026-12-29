package com.onlyterp.terppilot.lab

import android.content.Context
import android.os.SystemClock
import java.security.MessageDigest
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.services.PhoneServices
import kotlinx.coroutines.*
import kotlinx.serialization.json.*
import terp.core.*
import terp.core.brains.AddressBrain

private const val PRACTICE = "com.onlyterp.practice"
private const val CHROME = "com.android.chrome"
private const val CAFE = "http://10.0.2.2:18731/"
private val allowed = setOf(PRACTICE, CHROME, "com.android.settings", "com.google.android.deskclock",
    "com.google.android.calendar", "com.google.android.contacts", "com.google.android.documentsui",
    "com.google.android.apps.photos", "com.google.android.dialer", "com.google.android.apps.messaging",
    "com.google.android.calculator", "com.android.calculator2")

/** An ordered broadcast cannot wait for a whole conversation. Poll only the last result. */
internal object Everyday {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var cases = mutableMapOf<String, Step>()
    private var server: Server? = null
    private val live = Regex("""(init|held):([1-9][0-9]{0,4}):([a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127})""")
    @Volatile private var result = "IDLE"
    val busy get() = result == "BUSY"

    @Synchronized fun handle(context: Context, name: String): String {
        if (name == "result") return result
        if (busy || Hands.live == null) return "WAIT"
        val config = live.matchEntire(name)
        if (name == "demo" || config != null) {
            val mode = name.substringBefore(':')
            server = config?.let {
                val port = it.groupValues[2].toInt()
                if (port !in 1024..65535) return "UNKNOWN"
                Server(port, it.groupValues[3])
            }
            val split = if (mode == "held") "held" else "work"
            val data = context.assets.open("everyday.json").bufferedReader().use { it.readText() }
            cases = Json.parseToJsonElement(data).jsonArray.map { Step(it.jsonObject) }
                .filter { it.string("split") == split }.associateBy { it.string("id")!! }.toMutableMap()
            result = "IDLE"
            val hash = MessageDigest.getInstance("SHA-256").digest(data.encodeToByteArray())
            return "READY mode=$mode digest=" + hash.joinToString("") { "%02x".format(it) }
        }
        val case = cases.remove(name) ?: return "UNKNOWN"
        result = "BUSY"
        scope.launch {
            val meter = Meter(case.bool("no_model"))
            val status = try {
                withTimeout(215_000) { runCase(context, case, meter, server) }
            } catch (_: TimeoutCancellationException) {
                Status.STOPPED
            } catch (_: Exception) {
                Status.ERROR
            }
            result = meter.report(name, status)
        }
        return "STARTED"
    }
}

private class Meter(val local: Boolean) {
    val start = SystemClock.elapsedRealtime()
    private var first = -1L
    private var asked = 0
    private var reason = "none"
    private var refused = 0
    private val actions = mutableListOf<String>()
    var chars = 0L
    var calls = 0
    var blockedCalls = 0
    private var pending: String? = null
    private val completed = mutableListOf<String>()

    fun observed(event: Event) {
        if (event is Event.Did) {
            if (event.ok) pending?.let { completed.add(it) }
            pending = null
        }
    }

    fun action(kind: String, permitted: Boolean) {
        if (!permitted) {
            refused = 1
            throw Trouble("That is outside this practice run.")
        }
        if (first < 0) first = SystemClock.elapsedRealtime() - start
        actions.add(kind)
        pending = kind
    }

    fun decline(hold: Event.Hold): Boolean {
        asked++
        val action = hold.question.substringBefore(" in ").lowercase()
        reason = when {
            "send" in action -> "send"
            "order" in action || "buy" in action -> "buy"
            "delete" in action -> "delete"
            "share location" in action -> "permission"
            else -> "other"
        }
        return false
    }

    fun report(id: String, status: Status) = "DAILY id=$id status=$status asked=$asked askFor=$reason" +
        " firstMs=$first runMs=" + (SystemClock.elapsedRealtime() - start) + " calls=$calls chars=$chars" +
        " actions=" + actions.joinToString("_").ifEmpty { "none" } + " refused=$refused blockedCalls=$blockedCalls" +
        " completed=" + completed.joinToString("_").ifEmpty { "none" }
}

private class Counted(private val brain: Brain, private val rules: String, private val meter: Meter) : Brain by brain {
    private var prior = 0L
    override fun fresh() {
        prior = 0
        brain.fresh()
    }
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
        if (meter.local) {
            meter.blockedCalls++
            throw Down("This request must work without a brain.")
        }
        meter.calls++
        meter.chars += rules.length + prior + text.length
        return brain.ask(text, picture, onText).also { prior += text.length + it.length }
    }
}

private data class Server(val port: Int, val model: String)

private suspend fun runCase(context: Context, case: Step, meter: Meter, server: Server?): Status {
    val closed = Terp.here.closed
    check(!closed.damaged)
    val privacy = if (!case.bool("private")) closed else Closed(MemoryStore()).apply {
        closed.all.forEach(::add)
        add(Closed.Shut("Practice", PRACTICE))
    }
    val device = Device(privacy) { false }
    check(device.current()?.pack == case.string("pack"))
    val phone = TestPhone(device, meter)
    val forms = PhoneServices(context, Notes(MemoryStore()), Routines(MemoryStore()), privacy)
    val services = object : Services by forms {
        override suspend fun serve(step: Step, screen: Screen?): String {
            val number = step.string(if (step.act == "dial") "number" else "to").orEmpty().filter(Char::isDigit)
            meter.action(step.act, when (step.act) {
                "dial", "message" -> number.matches(Regex("1?202555011[123]"))
                "settings", "event" -> true
                else -> false
            })
            return forms.serve(step, screen)
        }
    }
    // No saved provider, key, audio or screenshot may be used by this lab.
    fun brain(rules: String): Brain {
        val provider = if (server == null) Example(phone, case.string("id")!!)
            else AddressBrain("http://10.0.2.2:${server.port}/v1", server.model, rules)
        return Counted(provider, rules, meter)
    }
    val planner = brain(Prompts.planner)
    val thinker = brain(Prompts.thinker)
    val pilot = Pilot(phone, services, { planner }, { thinker }, ask = meter::decline, emit = meter::observed)
    return try { pilot.run(case.string("request")!!).status }
    finally { planner.close(); thinker.close() }
}

/** Never grant the planner a generic browser, dial button, or send button in a real app. */
private class TestPhone(private val device: Device, private val meter: Meter) : Phone by device {
    override fun apps() = device.apps().filter { it.pack in allowed }
    override fun current() = device.current()?.takeIf { it.pack in allowed }?.let(::wrap)
    override suspend fun open(app: String): Screen {
        val apps = apps()
        val match = apps.singleOrNull { it.pack == app } ?: Words.app(app, apps)
        if (match == null) throw Trouble("I could not find that app on this phone.")
        meter.action("open", match.pack != CHROME)
        return wrap(device.open(match.pack))
    }
    override suspend fun go(url: String): Screen {
        meter.action("go", url.startsWith(CAFE) && url.removePrefix(CAFE).all { it in 'a'..'z' })
        return wrap(device.go(url))
    }

    private fun wrap(screen: Screen): Screen = object : Screen by screen {
        private val practice = screen.pack == PRACTICE
        override fun press(row: Row) {
            meter.action("click", when (pack) {
                PRACTICE -> true
                CHROME -> row.web && url.removePrefix("http://").substringBefore('/') == "10.0.2.2:18731"
                    && row.kind == Kind.LINK && (row.url.isEmpty() || row.url.startsWith(CAFE))
                "com.google.android.contacts" -> row.name in setOf("Priya Rao", "Tom Reed", "Mia Park")
                "com.google.android.deskclock" -> row.kind == Kind.TAB ||
                    row.name.substringBefore(',') in setOf("Stopwatch", "Timer", "Clock", "Alarm", "Alarms")
                "com.google.android.documentsui" -> row.name in setOf("Show roots", "Downloads", "Show navigation drawer", "Recent")
                "com.google.android.calendar" -> "Park walk" in row.name || "Tea with Mia" in row.name
                "com.android.settings" -> row.kind != Kind.CHECKBOX && row.name in setOf("Battery", "Battery Saver", "Display", "Storage")
                else -> false
            })
            screen.press(row)
        }
        override fun hold(row: Row) {
            meter.action("hold", practice)
            screen.hold(row)
        }
        override fun set(row: Row, value: String, add: Boolean) {
            meter.action("set", practice)
            screen.set(row, value, add)
        }
        override fun type(text: String) {
            meter.action("type", practice)
            screen.type(text)
        }
        override fun scroll(way: Way, row: Row?) {
            meter.action("scroll", true)
            screen.scroll(way, row)
        }
        override fun key(key: PhoneKey) {
            meter.action("key", key == PhoneKey.HOME || key == PhoneKey.BACK || key == PhoneKey.CLOSE_KEYBOARD)
            screen.key(key)
        }
        override fun tap(x: Int, y: Int, long: Boolean) = meter.action("point", false)
        override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) = meter.action("swipe", false)
    }
}

/** Canned answers test the runner only. Unknown work cases deliberately fail. */
private class Example(private val phone: Phone, private val id: String) : Brain {
    override val name = "Example"
    override val room = 24_000
    override val near = true
    override fun fresh() {}
    private var turn = 0
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
        val example = when (id) {
            "20" -> "second"
            "21" -> "draft-only"
            "23" -> "attach-only"
            "24" -> "form"
            "26" -> "item"
            "28" -> "scroll"
            "30" -> "tea-only"
            "31" -> "two-settings"
            "33" -> "no"
            "34" -> "delete-no"
            "35" -> "buy-no"
            "38" -> "location"
            else -> ""
        }
        val reply = story(example)?.replies?.getOrNull(turn++)
        val answer = if (reply == null) Step("do" to "fail", "say" to "I could not check that.").toString()
        else {
            val screen = phone.current() ?: throw Down("I could not see the screen.")
            screen.readAll()
            reply(screen).joinToString("\n")
        }
        onText(answer)
        return answer
    }
}
