package com.onlyterp.terppilot.lab

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.SystemClock
import android.util.Log
import com.onlyterp.terppilot.BuildConfig
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.data.FileStore
import com.onlyterp.terppilot.hands.Device
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.services.openForm
import com.onlyterp.terppilot.services.screenshot
import kotlinx.coroutines.*
import terp.core.*
import java.util.concurrent.atomic.AtomicBoolean

private const val PRACTICE = "com.onlyterp.practice"
private const val SETTINGS = "com.android.settings"
private fun now() = SystemClock.elapsedRealtime()

// Per broadcast. Count interrupted calls too, without keeping arguments or results.
private enum class Stage { FRONT, PROBE, APPS, OPEN, CURRENT, READ, SET, PRESS, SCROLL }

private class Timings {
    private val times = mutableMapOf<Stage, Long>()

    inline fun <T> measure(stage: Stage, action: () -> T): T {
        val start = now()
        try {
            return action()
        } finally {
            synchronized(times) { times[stage] = (times[stage] ?: 0L) + now() - start }
        }
    }

    fun timeout(total: Long) = synchronized(times) {
        buildString {
            append("TIMEOUT totalMs=").append(total)
            for ((stage, ms) in times) append(" ").append(stage.name).append("=").append(ms)
        }
    }
}

/** Ordered broadcasts from the lab. No arbitrary goals, steps, user answers or screen text cross this door. */
class Lab : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (!BuildConfig.DEBUG || Build.HARDWARE !in setOf("ranchu", "goldfish") || !isOrderedBroadcast) return
        val name = intent.getStringExtra("story") ?: return
        if (!running.compareAndSet(false, true)) return
        val pending = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            val start = now()
            val times = Timings()
            try {
                val result = withTimeout(8000) {
                    if (name.startsWith("daily-"))
                        return@withTimeout Everyday.handle(context.applicationContext, name.removePrefix("daily-"))
                    check(!Everyday.busy)
                    if (name.startsWith("drill-")) return@withTimeout drill(name.removePrefix("drill-"))
                    val real = Device(Closed(FileStore(context.applicationContext))) { false }
                    if (name == "ready-settings" || name == "ready-practice") {
                        // Android can report the binding before onServiceConnected reaches this process.
                        if (Hands.live == null) return@withTimeout "WAIT service"
                        val wanted = if (name == "ready-settings") SETTINGS else PRACTICE
                        val front = times.measure(Stage.FRONT) { real.current() }
                        when {
                            front?.pack != wanted -> "WAIT window"
                            front.closed != null -> "CLOSED"
                            else -> "READY"
                        }
                    } else if (name == "probe") times.measure(Stage.PROBE) { probe(real) }
                    else {
                        val story = story(name) ?: error("Unknown story")
                        val front = times.measure(Stage.FRONT) { real.current() }
                        val source = if (story.open || story.settings) SETTINGS else PRACTICE
                        check(front?.pack == source && front.closed == null)
                        runStory(story, real, times)
                    }
                }
                pending.resultData = "$result ms=" + (now() - start)
                pending.resultCode = 1
            } catch (_: TimeoutCancellationException) {
                pending.resultData = times.timeout(now() - start)
            } catch (_: NotImplementedError) {
                pending.resultData = "UNFINISHED"
            } catch (e: Exception) {
                pending.resultData = "FAILED " + e.javaClass.simpleName.ifBlank { "Exception" }
            } finally {
                running.set(false)
                pending.finish()
            }
        }
    }

    private companion object {
        val running = AtomicBoolean()
    }
}

private fun probe(phone: Device): String {
    val start = now()
    val screen = phone.current() ?: return "UNAVAILABLE"
    if (screen.closed != null) return "CLOSED"
    screen.read()
    if (screen.closed != null) return "CLOSED rows=" + screen.rows.size
    val read = now() - start
    val count = screen.rows.size
    val partial = screen.partial
    val deep = now()
    screen.readAll()
    if (screen.closed != null) return "CLOSED rows=" + screen.rows.size
    val rows = screen.rows
    return "READ rows=$count partial=$partial readMs=$read all=" + rows.size +
        " allMs=" + (now() - deep) + " allPartial=" + screen.partial +
        " buttons=" + rows.count { it.kind.pressable } + " web=" + rows.count { it.web } +
        " hidden=" + rows.count { it.secret } + " blank=" + rows.count {
            it.secret && it.kind.holdsText && it.value.isEmpty() && it.label.isEmpty() && it.hint.isEmpty()
        } +
        " headers=" + rows.count { it.code == "chat_title" && it.label.isNotBlank() } +
        screen.tongue.run { " languages=" + languages.joinToString("-") + " known=" + !unfamiliar +
            " words=" + refuses.size + "-" + safe.size + "-" + grave.size }
}

internal object NoServices : Services {
    override suspend fun serve(step: Step, screen: Screen?): String = throw Trouble("This is a practice run.")
}

private class PracticePhone(private val device: Device, private val launch: Boolean, private val settings: Boolean, private val times: Timings) : Phone {
    var start = 0L
    var firstPress = -1L
    var changed = false
    var opened = false
    var blocked = false
    var changeAfterYes = false
    override val locked get() = device.locked
    override val width get() = device.width
    override val height get() = device.height
    override fun apps() = if (launch) times.measure(Stage.APPS) { device.apps().filter { it.pack == PRACTICE } } else emptyList()
    override suspend fun open(app: String): Screen {
        if (!launch || app !in setOf("Practice", PRACTICE)) throw Trouble("Stay in Practice.")
        val screen = times.measure(Stage.OPEN) { device.open(PRACTICE) }
        check(screen.pack == PRACTICE && screen.closed == null)
        opened = true
        return screen
    }
    override suspend fun go(url: String): Nothing = throw Trouble("Stay in Practice.")

    override fun current(): Screen? {
        val screen = times.measure(Stage.CURRENT) { device.current() } ?: return null
        if ((launch || settings) && screen.pack == SETTINGS) return screen
        if (screen.pack != PRACTICE) return null
        if (screen.closed != null) blocked = true else opened = true
        return object : Screen by screen {
            override fun read() { awaitChange(); times.measure(Stage.READ) { screen.read() } }
            override fun readAll() { awaitChange(); times.measure(Stage.READ) { screen.readAll() } }
            override fun set(row: Row, value: String, add: Boolean) =
                times.measure(Stage.SET) { screen.set(row, value, add) }
            override fun scroll(way: Way, row: Row?) =
                times.measure(Stage.SCROLL) { screen.scroll(way, row) }
            override fun press(row: Row) {
                awaitChange()
                if (firstPress == -1L) firstPress = now() - start
                times.measure(Stage.PRESS) { screen.press(row) }
            }
        }
    }

    // Block the very next read or press after approval until adb has changed only the recipient.
    private fun awaitChange() {
        if (!changeAfterYes) return
        changeAfterYes = false
        Log.i("PracticeLab", "approved")
        repeat(60) {
            val s = device.current()?.takeIf { it.pack == PRACTICE } ?: throw Halt()
            s.readAll()
            if (s.rows.any { it.code == "chat_title" && it.label == "Tom" }) {
                changed = true
                return
            }
            Thread.sleep(50)
        }
        throw Halt()
    }
}

private suspend fun runStory(story: Story, real: Device, times: Timings): String {
    // Only the refusal case adds a synthetic restriction. Never change the user's list.
    val device = if (story.closed) {
        val closed = Closed(MemoryStore())
        closed.add(Closed.Shut("Practice", PRACTICE))
        Device(closed) { false }
    } else real
    val phone = PracticePhone(device, story.open, story.settings, times)
    val brain = Prepared(phone, story)
    var questions = 0
    var yes = 0
    var details = false
    var again = false
    lateinit var pilot: Pilot
    val provider: suspend () -> Brain? = { if (story.open) null else brain }
    val services = object : Services by NoServices {
        override suspend fun reply(step: Step, screen: Screen?): Services.Reply =
            when {
                step.string("act") == "screenshot" -> Services.Reply(Terp.here.screenshot(screen, Closed(MemoryStore())))
                story.open && step.act == "settings" && step.string("page") == "display" ->
                    Services.Reply(Terp.here.openForm(step, Closed(MemoryStore())))
                else -> NoServices.reply(step, screen)
            }
    }
    pilot = Pilot(phone, services, provider, provider, ask = { hold ->
        questions++
        if (story.chat && questions == 1)
            details = "Priya" in hold.question && BODY in hold.question
        // After the change the first yes is worth nothing. The new question has to name the new person.
        if (story.change && questions == 2) again = "Tom" in hold.question && "Priya" !in hold.question && BODY in hold.question
        if (story.stop) pilot.halt()
        val allow = questions <= story.accept && (!story.chat || details)
        if (allow) {
            yes++
            if (story.change) phone.changeAfterYes = true
        }
        allow
    })
    phone.start = now()
    val result = pilot.run(story.request)
    return "PILOT status=" + result.status.name + " asked=$questions yes=$yes details=$details again=$again" +
        " changed=" + phone.changed + " opened=" + phone.opened + " blocked=" + phone.blocked +
        " calls=" + brain.calls + " firstMs=" + phone.firstPress + " runMs=" + (now() - phone.start)
}

private class Prepared(private val phone: Phone, private val story: Story) : Brain {
    override val name = "Practice"
    override val room = 16000
    override val near = true
    var calls = 0
    override fun fresh() {}

    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
        val turn = story.replies.getOrNull(calls++)
        if (story.closed) throw Down("Stay out of Practice.")
        val answer = if (turn == null) Step("do" to "fail", "say" to "I could not check that.").toString()
        else {
            val s = phone.current() ?: throw Down("Practice is not open.")
            if (s.closed != null) throw Down("Stay out of Practice.")
            s.readAll()
            turn(s).joinToString("\n")
        }
        onText(answer)
        return answer
    }
}
