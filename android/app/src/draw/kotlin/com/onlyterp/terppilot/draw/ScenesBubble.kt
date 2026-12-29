package com.onlyterp.terppilot.draw

import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.bubble.Board
import com.onlyterp.terppilot.bubble.Obstruction
import com.onlyterp.terppilot.bubble.NEEDS_BRAIN
import com.onlyterp.terppilot.bubble.PRIVATE
import com.onlyterp.terppilot.draw.Scene.Behind
import com.onlyterp.terppilot.draw.Stage.Hand
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.voice.missing
import org.robolectric.Shadows.shadowOf
import terp.core.*
import terp.core.Asked.*
import terp.core.Routines.Routine
import terp.core.View.Mode
import java.math.BigDecimal

private val usual = Settings.All(welcomed = true, speaks = false)
private val local = usual.copy(brain = Settings.BrainKind.ADDRESS, address = "http://192.168.1.20:8080/v1", model = "qwen4-27b")
private const val ASKED = "Text Priya that I’m ten minutes late"
private const val LATE = "I am ten minutes late."
private const val LONG = "I am ten minutes late. Please start without me and order the soup, and keep the window seat if you can.\n\n" +
    "I will bring the tickets, the blue umbrella and the book that Mia left in the car. Tom has the map and the keys to the boat house, so nobody has to wait at the gate. " +
    "If it rains we meet at the café beside the station instead. It is open until ten, and the last train home leaves at a quarter past."
internal val fullDraft = LONG.replace("beside", "near").also { check(it.length == 400) }
private val messages = App("Messages", MESSAGES)
private val shop = App("Green Street Market", SHOP)
private fun send(text: String = LATE, vararg to: Who = arrayOf(Who("Priya")), unknown: Set<Part> = emptySet()) = Asked(Deed.SEND, "Send", messages, to = to.toList(), body = text, unknown = unknown)

private fun did(vararg what: String) = what.map { Event.Did(it) }
private val steps = did("Opened Messages", "Pressed “Priya”", "Wrote text in “Text message”")
private fun asks(asked: Asked?, again: Boolean = false, question: String = "Press “Send” in Messages (“Priya”)?\nTo: Priya\nText message — “$LATE”") =
    View(Mode.ASKING, ASKED, steps = steps, question = question, asked = asked, again = again)
private fun ended(status: Status, say: String, heard: String = "", model: Boolean = false) = View(Mode.DONE, heard, outcome = Outcome(status, say, usedModel = model))

internal const val VOICE = "Install a voice for this language on your phone first."
/** It could not be read out, as the session tells it. */
internal fun View.noted() = copy(outcome = outcome!!.run { copy(say = "$say\n$VOICE") })

/** With "I'd rather type" from the first start. The next scene starts without it. */
private fun Hand.typist(act: () -> Unit) {
    val saved = app.getSharedPreferences("permission_requests", 0)
    saved.edit().putBoolean(com.onlyterp.terppilot.ui.PREFERS, true).commit()
    try { act() } finally { saved.edit().remove(com.onlyterp.terppilot.ui.PREFERS).commit() }
}

private fun bubble(name: String, view: View = View(), behind: Behind = Behind.CHAT, settings: Settings.All = usual, look: terp.core.Look.All = terp.core.Look.All(), microphone: Boolean = true,
    fill: com.onlyterp.terppilot.Terp.() -> Unit = {}, then: Hand.() -> Unit = {}) =
    Scene("Bubble$name", view = view, behind = behind, settings = settings, look = look, microphone = microphone, fill = fill, then = then)

private fun Hand.last() { while (there(S.bubble_next)) tap(S.bubble_next); pass(1000) }
private val Hand.board get() = bubble.javaClass.getDeclaredField("board").apply { isAccessible = true }.get(bubble) as Board

private fun Hand.blockedBy(what: Obstruction) {
    covered()
    val q = board.asking!!
    q.javaClass.getDeclaredMethod("setObstruction", Obstruction::class.java).apply { isAccessible = true }.invoke(q, what)
    Stage.settle()
}

private val left = terp.core.Look.All(right = false)
private fun Hand.expire() { pass(179_000); next { it.copy(mode = Mode.WORKING, question = null, asked = null) }; show(ended(Status.DECLINED, "Okay, I left it alone.", ASKED)) }
/** There is no voice here, so reading aloud fails as on a phone without one. */
private fun Hand.mute() { tap(S.bubble_read); pass(10_000) }
private fun ears(on: Boolean) = org.robolectric.shadows.ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(on)

internal val bubbleScenes = listOf(
    // At rest
    bubble("Idle"),
    bubble("Small", look = terp.core.Look.All(size = terp.core.Look.Size.SMALL, right = false)),
    bubble("Large", look = terp.core.Look.All(size = terp.core.Look.Size.LARGE, fade = 40)),
    bubble("Tab", behind = Behind.LIST, look = terp.core.Look.All(tuck = true)),
    bubble("TabLeft", behind = Behind.LIST, look = terp.core.Look.All(tuck = true, right = false)),
    bubble("Marks", View(numbers = listOf(Box(42, 242, 490, 352), Box(42, 525, 455, 635), Box(42, 667, 560, 777)), mark = Event.Mark(Box(42, 2181, 1040, 2307), "Text message"))),

    // Listening and working
    bubble("Listening", View(Mode.LISTENING, level = .3f), Behind.LIST),
    bubble("Heard", View(Mode.LISTENING, "Set a timer for ten minutes", .8f), Behind.LIST),
    bubble("Working", View(Mode.WORKING, ASKED, steps = steps, touch = Event.Touch(Box(42, 525, 455, 635)))),
    bubble("WorkingFirst", View(Mode.WORKING, ASKED)),
    bubble("ChartDraft", View(Mode.DONE, outcome = Outcome(Status.ANSWER, "[ Start ]\n  ↓\n[ Review ]\n  ↓\n[ Finish ]", flowchart = true)), Behind.LIST),
    bubble("WakeArmed", View(Mode.LISTENING, wake = View.Wake.ARMED), Behind.LIST),
    bubble("ModelPlanning", View(Mode.WORKING, ASKED, planning = true)),
    bubble("ModelNext", View(Mode.WORKING, ASKED, steps = steps, planning = true)),
    bubble("WorkingSteps", View(Mode.WORKING, ASKED, steps = steps + Event.Did("Pressed “Send”", false)), then = { tap(S.bubble_steps) }),

    // How it ended
    bubble("Answer", ended(Status.ANSWER, "The museum opens at ten tomorrow. The last tour starts at four, and it is free on Sundays."), Behind.LIST),
    bubble("AnswerShort", ended(Status.ANSWER, "It’s 9:41."), Behind.LIST),
    bubble("AnswerVoice", ended(Status.ANSWER, "The battery is at 100% and charging.").noted(), Behind.LIST),
    bubble("AnswerLongVoice", ended(Status.ANSWER, "$LONG\n\n$LONG").noted(), Behind.LIST),
    bubble("TroubleVoice", ended(Status.FAIL, "I couldn’t find Spotify on this phone.").noted()),
    bubble("AnswerLong", ended(Status.ANSWER, List(5) { LONG }.joinToString("\n\n")), Behind.LIST),
    bubble("SetupDone", ended(Status.DONE, "The timer is running."), settings = usual.copy(welcomed = false)),
    bubble("Done", ended(Status.DONE, "Sent to Priya: “$LATE”")),
    bubble("Unproven", ended(Status.UNPROVEN, "I pressed Start, but couldn’t see the timer. Please look in Clock.")),
    bubble("Stopped", ended(Status.STOPPED, "Stopped.")),
    bubble("Trouble", ended(Status.FAIL, "I couldn’t find Spotify on this phone.")),
    bubble("Private", ended(Status.FAIL, "$PRIVATE You can change that in Settings.")),
    bubble("NoBrain", ended(Status.FAIL, NEEDS_BRAIN, "What could I bring to dinner with Priya and Tom on Saturday?")),
    bubble("NoReply", ended(Status.ERROR, "The server at 192.168.1.20 didn’t answer.", model = true), settings = local),
    bubble("Offline", ended(Status.ERROR, "The server didn’t answer.", ASKED, true), settings = local,
        fill = { shadowOf(getSystemService(android.net.ConnectivityManager::class.java)).setActiveNetworkInfo(null) }),
    bubble("NoSpeech", ended(Status.ERROR, missing)),
    bubble("ReaderSpeaks", ended(Status.ERROR, "Your screen reader is still speaking."), Behind.LIST),
    bubble("MicOff", behind = Behind.LIST, microphone = false, then = { bubble() }),
    // Chose typing in the first start: the same tap opens the field.
    bubble("MicOffTypist", behind = Behind.LIST, microphone = false, then = { typist { bubble() }; keyboard() }),
    bubble("NoEars", behind = Behind.LIST, settings = usual.copy(nearEars = true), then = { ears(false); bubble(); ears(true) }),
    bubble("Silent", View(Mode.LISTENING), Behind.LIST, then = { show(View()) }),

    // Typing and the controls
    bubble("Typing", behind = Behind.LIST, fill = { for (name in listOf("Morning", "Evening")) routines.save(Routine(name, listOf("Turn on do not disturb"))) },
        then = { hold(); tap(S.bubble_write); keyboard(); type("What time is it?") }),
    bubble("TypingAnswer", ended(Status.ASK, "Which Tom do you mean, Tom Reed or Tom from the football club?", "Text Tom that I’m late").copy(finishedAt = System.currentTimeMillis()), then = { tap(S.bubble_write); keyboard(); type("Tom Reed") }),
    bubble("TypingChoice", ended(Status.ASK, FOUR_TOMS, "Text Tom that I’m late").copy(finishedAt = System.currentTimeMillis()), then = { tap(S.bubble_write); keyboard(); type("Tom Hughes") }),
    bubble("TypingArabic", then = { hold(); tap(S.bubble_write); keyboard(); type("سأصل في السادسة.") }),
    bubble("TypingLong", then = { hold(); tap(S.bubble_write); keyboard(); type(fullDraft) }),
    bubble("Review", then = { hold(); tap(S.bubble_write); type(fullDraft); tap(S.bubble_review) }),
    bubble("ControlsLarge", behind = Behind.LIST, look = terp.core.Look.All(size = terp.core.Look.Size.LARGE), then = { hold() }),
    bubble("Controls", behind = Behind.LIST, then = { front(MESSAGES); hold() }),
    bubble("ControlsWorking", View(Mode.WORKING, ASKED, steps = did("Opened Messages")), then = { front(MESSAGES); hold() }),

    // The question
    bubble("Question", asks(send())),
    bubble("QuestionLeft", asks(send()), look = left),
    bubble("QuestionSpoken", asks(send()), settings = usual.copy(speaks = true), then = { readOut() }),
    bubble("QuestionReading", asks(send(), question = String("Should I send this to Priya in Messages? I am ten minutes late.".toCharArray())), settings = usual.copy(speaks = true), then = {
        val manager = shadowOf(app.getSystemService(android.view.accessibility.AccessibilityManager::class.java))
        manager.setTouchExplorationEnabled(true)
        try { board.asking!!.still(true); pass(2000) } finally { manager.setTouchExplorationEnabled(false) }
    }),
    bubble("QuestionHears", asks(send()), settings = usual.copy(speaks = true), then = { readOut(); board.hears = true; Stage.settle() }),
    bubble("QuestionSpokenLast", asks(send(LONG)), settings = usual.copy(speaks = true), then = { readOut(); last() }),
    bubble("QuestionHearsLast", asks(send(LONG)), settings = usual.copy(speaks = true), then = { readOut(); last(); board.hears = true; Stage.settle() }),
    bubble("QuestionReader", asks(send()), settings = usual.copy(speaks = true), then = { readOut(); next { it.copy(answer = app.says(Line(PhoneText.READER_SPEAKS))) }; pass(2000) }),
    bubble("QuestionReaderLast", asks(send(LONG)), settings = usual.copy(speaks = true), then = { readOut(); last(); next { it.copy(answer = app.says(Line(PhoneText.READER_SPEAKS))) }; pass(2000) }),
    bubble("QuestionAsleep", asks(send()), then = { next { it.copy(question = it.question + " ", steps = steps.dropLast(1)) } }),
    bubble("QuestionAgain", asks(send(), again = true)),
    bubble("QuestionMinute", asks(send()), then = { pass(120_000) }),
    bubble("QuestionSpokenMinute", asks(send()), settings = usual.copy(speaks = true), then = { readOut(); pass(120_000) }),
    bubble("QuestionUnclear", asks(send()), then = { covered(); tap(S.brain_check_again) }),
    bubble("QuestionKeyboard", asks(send()), then = { blockedBy(Obstruction.KEYBOARD) }),
    bubble("QuestionWindow", asks(send()), then = { blockedBy(Obstruction.WINDOW) }),
    bubble("QuestionCovered", asks(send()), then = { covered() }),
    bubble("QuestionPages", asks(send(LONG + "\n\n" + LONG, Who("Priya"), Who("Tom"), Who("Mia")))),
    bubble("QuestionTurn", asks(send(LONG + "\n\n" + LONG, Who("Priya"), Who("Tom"), Who("Mia"))), then = { if (there(S.bubble_next)) tap(S.bubble_next); pass(1000) }),
    bubble("QuestionMiddle", asks(send(List(4) { LONG }.joinToString("\n\n"))), then = { if (there(S.bubble_next)) tap(S.bubble_next); pass(1000) }),
    bubble("QuestionLast", asks(send(LONG + "\n\n" + LONG, Who("Priya"), Who("Tom"), Who("Mia"))), then = { last() }),
    bubble("QuestionNumber", asks(send(LATE, Who("Priya", "+61 491 570 006")))),
    bubble("QuestionMail", asks(Asked(Deed.SEND, "Send", messages, to = listOf(Who("Mia", "mia@example.com")), body = LATE, boxes = listOf(Gate.Typed("Subject", "Saturday")), things = listOf("tickets.pdf")))),
    bubble("QuestionBuy", asks(Asked(Deed.BUY, "Buy now", shop, things = listOf("2 × Tea", "1 × Bread"), total = Total(BigDecimal("16.00"), "AUD"))), Behind.SHOP),
    bubble("QuestionDelete", asks(Asked(Deed.DELETE, "Delete", App("Notes", "com.example.notes"), things = listOf("Garden plan", "Paint colours"), forever = true)), Behind.LIST),
    bubble("QuestionCall", asks(Asked(Deed.CALL, "Call", App("Phone", "com.example.phone"), to = listOf(Who("Tom", "+61 491 570 006"))))),
    bubble("QuestionStop", asks(send()), then = { tap(S.bubble_show_app); show(ended(Status.DECLINED, "Okay, I left it alone.")) }),
    bubble("QuestionTooLong", asks(send(List(24) { LONG }.joinToString("\n\n")))),
    bubble("QuestionUnknown", asks(Asked(Deed.PRESS, "Weiter", App("Browser", "com.example.browser", "example.com"), page = "Library card",
        boxes = listOf(Gate.Typed("Name", "Mia")), unknown = setOf(Part.WHAT))), Behind.LIST),
    bubble("QuestionPress", asks(Asked(Deed.SEND, "Submit", App("Browser", "com.example.browser", "example.com"), page = "Library card", form = true, boxes = listOf(Gate.Typed("Name", "Mia"))), question = "Send this form to example.com (“Library card”)?\nName — “Mia”"), Behind.LIST),
    bubble("QuestionPressBare", asks(Asked(Deed.PRESS, "Continue", App("Browser", "com.example.browser", "example.com"), page = "Library card"), question = "Press “Continue” in Browser (“Library card”)?"), Behind.LIST),
    bubble("QuestionSave", asks(Asked(Deed.SAVE, "Save", App("Clock", "com.example.clock"), page = "Alarm", boxes = listOf(Gate.Typed("Label", "Morning run")), things = listOf("Vibrate", "Sound: Bells"))), Behind.LIST),
    bubble("QuestionPlain", asks(null)),
    bubble("QuestionWho", asks(send(unknown = setOf(Part.WHO)))),
    bubble("QuestionTwo", asks(Asked(Deed.PAY, "Pay", shop, to = listOf(Who("Tom")), unknown = setOf(Part.WHICH, Part.TOTAL))), Behind.SHOP),
    bubble("QuestionArabic", asks(Asked(Deed.SEND, "إرسال", App("الرسائل", MESSAGES), to = listOf(Who("بريا")), body = "سأصل في السادسة.")), look = left),
    bubble("Expired", asks(send()), then = { expire() }),
    bubble("ExpiredFirst", asks(send()).copy(steps = emptyList()), then = { expire() }),
    bubble("DraftLeft", asks(send()), then = { expire(); tap(S.lists_again); keyboard() }),
    bubble("Mute", ended(Status.ANSWER, "The museum opens at ten tomorrow. The last tour starts at four, and it is free on Sundays."), Behind.LIST, then = { mute() }),
    bubble("Locked", asks(send()), then = { lock(); show(View()); unlock() }),
    bubble("Unsure", asks(send()), then = { tap(S.bubble_yes_send); next { it.copy(mode = Mode.WORKING, question = null, asked = null) }; lock(); show(View()); unlock() }),
)
