package com.onlyterp.terppilot.bubble

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.ui.OneOnly
import com.onlyterp.terppilot.ui.Page
import com.onlyterp.terppilot.voice.PhoneVoice.Said
import com.onlyterp.terppilot.voice.missing
import terp.core.Asked
import terp.core.Line
import terp.core.Outcome
import terp.core.Session
import terp.core.Status
import terp.core.View as State
import terp.core.View.Mode

/** The windows that can be open beside the bubble, one at a time. */
internal enum class Card { FLOW, MENU, TYPE, QUESTION }

/** What there is to say that no request says by itself. */
internal sealed interface Note {
    data object Silent : Note
    data object MicOff : Note
    /** Nothing on this phone can hear, so a permission wouldn't help. */
    data object NoEars : Note
    class Stopped : Note
    /** The question is gone. [heard] is what to ask for again, and [begun] says that a part of it was done already. */
    data class Expired(val asked: Asked?, val heard: String, val begun: Boolean = false) : Note
    data class Locked(val asked: Asked?, val heard: String, val begun: Boolean = false) : Note
    /** It may have been done already. */
    data class Unsure(val app: String) : Note
}

/** What went wrong, where there is a better way on than the sentence of core. */
internal enum class Trouble { PRIVATE, BRAIN, OFFLINE, REPLY, SPEECH, READER }

/** Core says this, before it is translated, about an app on the private list, and if a request needs a brain and there is none. A test holds them together. */
internal val PRIVATE = Line.Key.PRIVATE_STAY_OUT.english
internal val NEEDS_BRAIN = Line.Key.CHOOSE_BRAIN.english

internal fun trouble(result: Outcome, brain: Boolean, online: Boolean): Trouble? = when {
    result.status == Status.FAIL && result.english.startsWith(PRIVATE) -> Trouble.PRIVATE
    result.status == Status.FAIL && !brain && result.english.startsWith(NEEDS_BRAIN) -> Trouble.BRAIN
    result.status != Status.ERROR -> null
    result.english.startsWith(missing) -> Trouble.SPEECH
    result.english == PhoneText.READER_SPEAKS.english -> Trouble.READER
    !result.usedModel || !brain -> null
    !online -> Trouble.OFFLINE
    // It did answer, only not well.
    listOf("The model ", "The reply ", "Settings changed", "Something went wrong").any(result.english::startsWith) -> null
    else -> Trouble.REPLY
}

/** What the board needs of the phone. */
internal interface Outside {
    /** In milliseconds, as touches count them. */
    fun now(): Long
    val locked: Boolean
    val microphone: Boolean
    /** Chose "I'd rather type" and never allowed the microphone. */
    val types: Boolean get() = false
    /** Is there anything that turns speech into text? */
    val ears: Boolean get() = true
    /** Answers are read out, and what is said then stays on this phone. Only then a question can be answered by voice. */
    val answers: Boolean
    fun obstruction(): Obstruction = Obstruction.UNKNOWN
    val reader: Boolean get() = false
    val online: Boolean
    /** Is there one? */
    val brain: Boolean
    /** The first start is not over, and the request that it asks for has led into another app. */
    val setup: Boolean get() = false
    /** [failed] gets the reason if it can't be read out. */
    fun read(text: String, failed: (String) -> Unit)
    fun hush()
    fun copy(text: String)
    fun open(page: Page)
    fun later(at: Long, block: () -> Unit)
    /** So long a text stays that goes by itself: [time], or longer if the person set that in Android. */
    fun stays(time: Int): Long = time.toLong()
}

/** In pixels: how [wide] and [high] a card can be, and the width that it has if it needs every bit. [low]: the phone lies on its side. */
internal data class Room(val wide: Int = 0, val high: Int = 0, val most: Int = 0, val low: Boolean = false, val right: Boolean = true, val narrow: Boolean = false)

/** One question on the screen, with its gate. The cards ask here and never the session. */
internal class Asking(val question: String, val asked: Asked?, val again: Boolean, val heard: String, /** What the session had said before it asked. */ val before: String, val begun: Boolean, private val phone: Outside,
    private val session: Session, tell: (terp.core.Shown) -> Unit, answer: (Boolean) -> Unit, here: () -> Boolean) {
    /** The gate as the card draws it. */
    data class Gate(val shut: Consent.Shut?, val page: Int, val pages: Int, val wakes: Long, val sleep: Long, val covered: Boolean)

    var expires by mutableStateOf(session.passed() + (session.questionTime(question) ?: 180_000L))
        private set
    fun timeToWarning() = expires - session.passed() - 60_000
    private fun turn(change: Consent.() -> Unit) {
        val old = gate.page
        with(change)
        if (gate.page != old) session.questionTime(question, turned = true)?.let { expires = session.passed() + it }
    }
    var answered: Boolean? = null
        private set
    private val consent = Consent(asked?.yes != false, phone::now, tell, { answered = it; answer(it) }, here)
    var gate by mutableStateOf(look())
        private set

    private fun look() = with(consent) { Gate(shut, shown?.page ?: 0, shown?.pages ?: 0, wakes, sleep, covered) }
    private fun <T> with(change: Consent.() -> T): T = consent.change().also { consent.pass(); gate = look() }

    // TerpPilot's own actions, such as a note or a routine, come without facts: the question itself says all of it.
    // Keep the original context requirement even for an action whose words are clear.
    val reviewable = asked == null || asked.yes && (asked.deed != Asked.Deed.PRESS || terp.core.Gate.knownPress(asked) && with(asked) {
        how in setOf(Asked.How.ON, Asked.How.OFF, Asked.How.SET) && word.isNotBlank() ||
            body.isNotBlank() || boxes.isNotEmpty() || things.isNotEmpty() || says.isNotEmpty() || to.isNotEmpty() || total != null
    })
    fun cut(pages: Int?) = with { cut(pages.takeIf { reviewable }) }
    fun next() = turn { next() }
    fun back() = turn { back() }
    var obstruction by mutableStateOf<Obstruction?>(null)
        private set
    fun cover(on: Boolean) {
        if (on == gate.covered) return
        obstruction = null
        with { cover(on) }
    }
    fun checkAgain() {
        if (!gate.covered || answered != null || phone.locked) return
        obstruction = phone.obstruction()
        if (obstruction == Obstruction.CLEAR) cover(false)
    }
    fun still(near: Boolean) {
        with { still(near) }
        phone.later(gate.wakes) { with { } }
    }
    fun yes(since: Long? = null) = with { if (since == null) yes() else yes(since) }
    fun no() = with { no() }
    /** The person goes on in the app. So there is no need to tell them how it ended. */
    var left = false
        private set
    fun leave() { left = true; with { leave() } }
}

/** What the bubble shows and what its buttons do. The windows are in [Bubble]. Everything here runs on the main thread. */
internal class Board(private val session: Session, private val phone: Outside) {
    var view by mutableStateOf(session.view.value.takeIf { it.mode == Mode.DONE }?.copy(level = 0f) ?: State())
        private set
    /** How loud it is. By itself, because it changes many times a second and only the bars follow it. */
    var level by mutableFloatStateOf(0f)
        private set
    var note by mutableStateOf<Note?>(null)
        private set
    var asking by mutableStateOf<Asking?>(null)
        private set
    /** MENU, TYPE or nothing. */
    var open by mutableStateOf<Card?>(null)
        private set
    var steps by mutableStateOf(false)
        private set
    val draft = session.bubbleDraft
    /** Where the bubble stands, and the room there is for a card. */
    var room by mutableStateOf(Room())
    /** The question found no room for the bubble above it, or it takes the last bit of the screen's edge. */
    var inside by mutableStateOf(false)
        private set
    var tight by mutableStateOf(false)
        private set
    /** Up to two of the person's routines, to pick instead of typing. */
    var routines by mutableStateOf(emptyList<String>())
    /** When the finger that presses just now came down. Nothing: it was no finger, but TalkBack, a switch or a key. */
    var finger: () -> Long? = { null }
    /** The microphone is in use. */
    var hears by mutableStateOf(false)
    var saying by mutableStateOf<Said?>(null)
    var said by mutableStateOf<Said?>(null)
    val setup get() = phone.setup
    /** Why the result can't be read out. */
    var mute by mutableStateOf<String?>(null)
        private set
    /** The request in the field had begun once, so the app may still hold a part of it. */
    var resumed by mutableStateOf(session.bubbleBefore.isNotEmpty())
        private set
    /** The result was put away, or somebody wants it to stay. What ended before there was this bubble stands on Home. */
    private var closed by mutableStateOf(session.view.value.mode == Mode.DONE)
    private var held by mutableStateOf(false)
    /** This request was typed here. Its card had the screen reader, so the answer to it gets it again. */
    var typedHere = false
        private set

    /** Another card may be due now. The windows follow, not only what stands in them. */
    var changed: () -> Unit = {}

    /** Ended by the person, so there is nothing to tell about it. */
    private var quiet = false
    /** The yes that is being carried out. */
    private var sent: Asked? = null
    private var gone: Pair<Any, Long>? = null

    val card: Card? get() = when {
        asking != null -> Card.QUESTION
        open != null -> open
        note != null || view.mode == Mode.LISTENING || view.mode == Mode.WORKING || view.mode == Mode.DONE && !closed && result.isNotBlank() -> Card.FLOW
        else -> null
    }
    val result: String get() = view.outcome?.say.orEmpty().ifBlank { view.answer }
    /** Without the [notes] below it, such as why it could not be read out. */
    val answer: String get() = view.outcome?.answer.orEmpty().ifBlank { view.answer }
    val notes: String get() = view.outcome?.notes.orEmpty()

    var trouble: Trouble? = null
        private set

    /** It closes by itself: a short result without trouble that nobody touches or hears just now. */
    val brief: Boolean get() = card == Card.FLOW && !setup && note == null && view.mode == Mode.DONE && !held && saying == null && result.length <= SHORT &&
        view.outcome?.status in setOf(Status.ANSWER, Status.DONE, Status.DECLINED, Status.STOPPED)

    fun update(shown: State) {
        level = shown.level
        val next = shown.copy(level = 0f)
        val old = view
        if (next == old && next.question === old.question && next.outcome === old.outcome) return
        if (next.outcome !== old.outcome) { trouble = next.outcome?.let { trouble(it, phone.brain, phone.online) }; mute = null }
        if (next.mode == Mode.LISTENING && old.mode != Mode.LISTENING || next.mode == Mode.WORKING && old.mode !in setOf(Mode.WORKING, Mode.ASKING) ||
            // A refusal can come so fast that nobody sees the work before it.
            next.mode == Mode.DONE && next.outcome !== old.outcome && old.mode in setOf(Mode.IDLE, Mode.DONE)) begin()
        if (next.question !== old.question || (next.mode == Mode.ASKING) != (asking != null)) {
            asking?.let { left(it, next) }
            asking = if (next.mode == Mode.ASKING && !next.question.isNullOrBlank()) ask(next) else null
            inside = false; tight = false
            if (asking != null) { open = null; note = null }
        }
        if (next.mode == Mode.IDLE && old.mode == Mode.LISTENING && !quiet && !phone.locked && old.heard.isBlank()) note = Note.Silent
        if (next.mode == Mode.DONE && old.mode == Mode.WORKING && (note == Note.MicOff || note == Note.NoEars)) { note = null; closed = false }
        if (cut(next) && old.mode == Mode.WORKING) sent?.let { gone = it to phone.now() }
        // A yes in the last two seconds counted after all.
        if (note is Note.Expired && next.mode == Mode.DONE && next.outcome?.status == Status.DONE) { note = null; closed = false }
        if (next.mode == Mode.IDLE || next.mode == Mode.DONE) { sent = null; steps = false }
        if (next.mode != old.mode || next.outcome !== old.outcome) held = false
        if (next.steps.lastOrNull() !== old.steps.lastOrNull()) closed = false
        view = next
        changed()
    }

    /** The phone locked, and that ended the request. */
    private fun cut(next: State) = next.mode == Mode.IDLE || phone.locked && next.outcome?.status == Status.STOPPED

    /** What the question found out when it was measured. */
    fun measured(inside: Boolean, tight: Boolean) {
        if (inside == this.inside && tight == this.tight) return
        this.inside = inside; this.tight = tight
        changed()
    }

    private fun begin() { note = null; closed = false; quiet = false; sent = null; gone = null; steps = false; if (open == Card.MENU) open = null }

    private fun ask(next: State): Asking {
        val question = next.question!!
        return Asking(question, next.asked, next.again, next.heard, next.answer, next.steps.isNotEmpty(), phone, session, { session.pages(question, it) }, { yes -> session.answer(question, yes) }) {
            !phone.locked && asking?.question === question && session.view.value.let { it.mode == Mode.ASKING && it.question === question }
        }
    }

    private fun left(old: Asking, next: State) {
        val asked = old.asked
        val expired = old.answered == null && session.passed() >= old.expires - 2000
        when {
            // Still there without an answer when the phone locks: see [lock].
            cut(next) -> if (old.answered == null) gone = old to phone.now()
            expired -> { note = Note.Expired(asked, old.heard, old.begun); closed = true }
            old.left -> {
                closed = true
                if (!phone.locked) {
                    val stopped = Note.Stopped()
                    note = stopped
                    phone.later(phone.now() + phone.stays(4000)) { if (note === stopped) { note = null; changed() } }
                }
            }
            old.answered != false -> sent = asked
        }
    }

    /** The screen went dark, or the phone locked. The app ends the request at the same time, before or after this. */
    fun lock() {
        val just = gone?.takeIf { phone.now() - it.second < 2000 }?.first
        val question = asking ?: just as? Asking
        val done = if (view.mode == Mode.WORKING) sent else just as? Asked
        when {
            question != null -> { question.no(); note = Note.Locked(question.asked, question.heard, question.begun) }
            done != null -> note = Note.Unsure(done.app.name)
            note !is Note.Locked && note !is Note.Unsure -> note = null
        }
        gone = null
        open = null
        changed()
    }

    // What the buttons do

    /** A tap on the bubble. */
    fun tap() = when {
        open != null -> closeOpen()
        asking != null -> speak()
        else -> talk()
    }

    /** A second time it ends what is being said. */
    fun talk() = listen(explicit = false)

    /** A reply to a clarification is a new utterance. It can never approve a pending action. */
    fun speakReply() {
        if (phone.locked || asking != null || view.mode != Mode.DONE || view.outcome?.status != Status.ASK ||
            session.view.value.run != view.run || session.view.value.mode != Mode.DONE) return
        listen(explicit = true)
    }

    private fun listen(explicit: Boolean) {
        open = null; typedHere = false
        // Nobody has to turn down the microphone at every tap.
        if (!explicit && view.mode != Mode.LISTENING && phone.types) return write()
        if (view.mode != Mode.LISTENING && !phone.ears) note = Note.NoEars
        else if (view.mode != Mode.LISTENING && !phone.microphone) note = Note.MicOff
        else { note = null; session.talk(null) }
        changed()
    }

    enum class Speech { NONE, WAIT, READ, READY, HEARS; val on get() = this == READ || this == READY || this == HEARS }
    /** May the question be answered by voice, and when? Never before all of it was read out and seen. */
    val speech: Speech get() {
        val q = asking ?: return Speech.NONE
        return when {
            !phone.answers || !phone.microphone || !q.reviewable -> Speech.NONE
            hears -> Speech.HEARS
            q.gate.shut == null && said?.text === q.question -> Speech.READY
            phone.reader && q.gate.shut == null && saying == null -> Speech.READ
            else -> Speech.WAIT
        }
    }
    /** The one gate for the bubble and for everything that stands for it in the card. */
    fun speak() {
        val q = asking?.takeUnless { phone.locked } ?: return
        when (speech) {
            Speech.READ -> session.readQuestion(q.question)
            Speech.READY, Speech.HEARS -> session.talk(q.question)
            else -> Unit
        }
    }

    fun menu() { if (asking == null) { session.endFollowUp(); open = Card.MENU; changed() } }
    fun write() {
        if (asking != null) return
        quiet = true
        session.cancelListening()
        note = null; closed = true; open = Card.TYPE
        changed()
    }
    fun closeOpen() { open = null; changed() }

    /** Only the long-press menu can exit. A stale tap must not close a newer question. */
    fun leave(closeApp: () -> Unit) {
        if (open != Card.MENU || asking != null || session.view.value.question != null) return
        open = null
        closeApp()
    }
    fun unfold() { steps = !steps; changed() }
    fun submit() {
        if (open != Card.TYPE || phone.locked || draft.value.isBlank()) return
        val text = draft.value
        earlier()
        say(text)
        typedHere = true
    }
    /** What is typed. A field that is just closing can still report the words that were sent with it: then they would wait for the next request. */
    fun typed(text: String) { if (open == Card.TYPE) draft.value = text }
    /** What was written before a request came back stands in the field again. */
    private fun earlier() {
        draft.value = session.bubbleBefore.lastOrNull()?.before.orEmpty()
        session.bubbleBefore = session.bubbleBefore.dropLast(1)
        resumed = session.bubbleBefore.isNotEmpty()
    }
    /** "Cancel" keeps what was typed. Only a request that came back and was left as it was goes. It stands in History. */
    fun putAway() {
        if (resumed && draft.value == session.bubbleBefore.lastOrNull()?.repeat) earlier()
        closeOpen()
    }
    /** Brings a request back to read. Run again by itself, it would do a second time what it did before the question. */
    fun resume(text: String) {
        if (asking != null) return
        val now = draft.value.takeIf { it != text }.orEmpty()
        val before = session.bubbleBefore
        session.bubbleBefore = if (now.isNotBlank() || before.isEmpty()) before + Session.Draft(now, text)
            else before.dropLast(1) + Session.Draft(before.last().before, text)
        draft.value = text
        resumed = true
        write()
    }
    fun say(text: String) {
        val words = text.trim()
        if (words.isEmpty()) return
        open = null; note = null
        // The first start practises one request. The page says so, and nothing else begins.
        if (OneOnly.lets(words)) session.say(words) else session.dismiss()
        changed()
    }
    /** Everything was deleted. That counts for words that were never sent, too. */
    fun forget() { draft.value = ""; session.bubbleBefore = emptyList(); resumed = false; gone = null; note = null; open = null; changed() }
    /** Ends the listening, and leaves nothing behind that has to be put away. */
    fun cancel() { stop(); session.dismiss() }
    fun stop() { quiet = true; open = null; session.stop(); changed() }
    fun close() {
        session.endFollowUp()
        open = null; typedHere = false
        if (saying != null) phone.hush()
        if (note != null) { note = null; closed = view.mode == Mode.DONE } else session.dismiss()
        changed()
    }
    /** Home said it, so nobody has to hear it a second time. */
    fun seen() {
        if (view.mode == Mode.DONE) closed = true
        if (note == Note.Silent) note = null
    }
    /** The same by itself. The app's own page still shows the result. */
    fun fade() { closed = true; changed() }
    /** Somebody touches the card, so it stays. */
    fun hold() { if (!held && view.mode == Mode.DONE) { held = true; changed() } }
    fun read() {
        session.endFollowUp()
        hold()
        if (saying != null) return phone.hush()
        mute = null
        val read = view.outcome
        // If the card says already why nothing can be heard, it does not say it twice.
        phone.read(answer) { if (view.outcome === read && it !in result.lines()) { mute = it; changed() } }
    }
    fun copy() { hold(); phone.copy(answer) }
    fun go(page: Page) { session.endFollowUp(); note = null; closed = true; open = null; changed(); phone.open(page) }

    companion object {
        const val SHORT = 120
        const val STAY = 8000
    }
}
