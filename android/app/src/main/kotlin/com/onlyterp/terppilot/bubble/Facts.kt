package com.onlyterp.terppilot.bubble

import android.content.Context
import android.icu.text.ListFormatter
import android.text.BidiFormatter
import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.R.string as S
import terp.core.Asked
import terp.core.Asked.*

/** The words of the card for one kind of deed. They never come from the app or a model. */
internal class Wording(@StringRes val ask: Int, @StringRes val yes: Int, @StringRes val no: Int, @StringRes val nothing: Int, @StringRes val locked: Int, @DrawableRes val sign: Int)

internal fun wording(asked: Asked?): Wording = when (asked?.deed) {
    Deed.SEND -> Wording(S.bubble_ask_send, S.bubble_yes_send, S.bubble_no_send, S.bubble_nothing_send, S.bubble_locked_send, R.drawable.s_send)
    Deed.POST -> Wording(S.bubble_ask_post, S.bubble_yes_post, S.bubble_no_post, S.bubble_nothing_post, S.bubble_locked_post, R.drawable.s_send)
    Deed.SHARE -> Wording(S.bubble_ask_share, S.bubble_yes_share, S.bubble_no_share, S.bubble_nothing_share, S.bubble_locked_share, R.drawable.s_share)
    Deed.CALL -> Wording(S.bubble_ask_call, S.bubble_yes_call, S.bubble_no_call, S.bubble_nothing_call, S.bubble_locked_call, R.drawable.s_call)
    Deed.BUY -> Wording(S.bubble_ask_buy, S.bubble_yes_buy, S.bubble_no_buy, S.bubble_nothing_buy, S.bubble_locked_buy, R.drawable.s_cart)
    Deed.PAY -> Wording(S.bubble_ask_pay, S.bubble_yes_pay, S.bubble_no_pay, S.bubble_nothing_pay, S.bubble_locked_pay, R.drawable.s_pay)
    Deed.BOOK -> Wording(S.bubble_ask_book, S.bubble_yes_book, S.bubble_no_book, S.bubble_nothing_book, S.bubble_locked_book, R.drawable.s_calendar)
    Deed.DELETE -> Wording(S.bubble_ask_delete, S.bubble_yes_delete, S.bubble_no_delete, S.bubble_nothing_delete, S.bubble_locked_delete, R.drawable.s_bin)
    Deed.INSTALL -> Wording(S.bubble_ask_install, S.bubble_yes_install, S.bubble_no_install, S.bubble_nothing_install, S.bubble_locked_install, R.drawable.s_download)
    Deed.SAVE -> Wording(S.bubble_ask_save, S.bubble_yes_save, S.bubble_no_save, S.bubble_nothing_save, S.bubble_locked_save, R.drawable.s_check)
    Deed.ALLOW -> Wording(S.bubble_ask_allow, S.bubble_yes_allow, S.bubble_no_allow, S.bubble_nothing_allow, S.bubble_locked_allow, R.drawable.s_key)
    Deed.PRESS -> {
        val named = asked.word.isNotBlank()
        val (ask, yes, no) = when (asked.how) {
            How.TAP -> Triple(if (named) S.bubble_ask_press else S.bubble_ask_press_here, S.bubble_yes_press, S.bubble_no_press)
            How.HOLD -> Triple(if (named) S.bubble_ask_hold else S.bubble_ask_hold_here, S.bubble_yes_hold, S.bubble_no_hold)
            How.SWIPE -> Triple(S.bubble_ask_swipe, S.bubble_yes_swipe, S.bubble_no_swipe)
            How.ENTER -> Triple(S.bubble_ask_enter, S.bubble_yes_press, S.bubble_no_press)
            How.ON -> Triple(if (named) S.bubble_ask_on else S.bubble_ask_other, S.bubble_yes_on, S.bubble_no_on)
            How.OFF -> Triple(if (named) S.bubble_ask_off else S.bubble_ask_other, S.bubble_yes_off, S.bubble_no_off)
            How.SET -> Triple(if (named) S.bubble_ask_set else S.bubble_ask_other, S.bubble_yes_set, S.bubble_no_set)
        }
        Wording(ask, yes, no, S.bubble_nothing_other, S.bubble_locked_other, R.drawable.s_check)
    }
    null -> Wording(S.bubble_ask_other, S.bubble_yes_other, S.bubble_no_other, S.bubble_nothing_other, S.bubble_locked_other, R.drawable.s_check)
}

/** One line on the paper of a question. */
internal class Bit(val text: String, val kind: Kind = Kind.LINE) { enum class Kind { TEXT, LINE, TOTAL, FOREVER } }

/** What the card says, in the order in which it is read. */
internal class Told(
    val title: String,
    /** "To Priya", or the shop. */
    val big: String,
    /** Numbers and addresses, where the app shows them. */
    val numbers: String,
    val app: String,
    val pack: String,
    /** The page in the app, or the site. */
    val where: String,
    /** The app is what stands in [big] already. */
    val shop: Boolean,
    /** Name and app in one line, for a page without room for more. */
    val line: String,
    val paper: List<Bit>,
) {
    /** All of the paper as one text, for a card with pages. */
    val text: String get() = paper.joinToString("\n") { it.text }

    /** What, to whom and where, without the text itself. */
    val short: String get() = listOf(title, big, numbers, app.takeUnless { shop }.orEmpty(), where).filter { it.isNotBlank() }.joinToString("\n")
}

/** Names and words of an app can run the other way than the sentence they stand in. They keep their direction, and so does the sentence. */
private fun own(text: String): String = BidiFormatter.getInstance().unicodeWrap(text) ?: text

/** [question] is the sentence of core. It is all there is if [asked] is missing, and it is there as well for a button that nobody knows. */
internal fun told(context: Context, question: String, asked: Asked?, again: Boolean): Told {
    val words = context.resources
    val title = if (asked?.form == true) words.getString(S.bubble_ask_form) else wording(asked).ask.let { if (asked?.deed == Deed.PRESS && asked.word.isNotBlank()) words.getString(it, own(asked.word)) else words.getString(it) }
    // Core puts this line under the first one. The card says it more loudly in another place.
    val sentence = question.lines().filterIndexed { i, _ -> !(again && i == 1) }.joinToString("\n")
    if (asked == null) return Told(title, "", "", "", "", "", false, "", listOf(Bit(sentence, Bit.Kind.TEXT)))

    val names = asked.to.map { own(it.name.ifBlank { it.number }) }
    val list = if (names.isEmpty()) "" else ListFormatter.getInstance(words.configuration.locales[0]).format(names)
    val calls = asked.deed == Deed.CALL
    val shop = names.isEmpty() && asked.deed in setOf(Deed.BUY, Deed.PAY, Deed.BOOK)
    val site = asked.app.site
    val app = own(asked.app.name)
    val numbers = asked.to.filter { it.name.isNotBlank() && it.number.isNotBlank() }
        .joinToString("\n") { if (asked.to.size == 1) own(it.number) else words.getString(S.bubble_who_app, own(it.name), own(it.number)) }
    val where = listOf(site, asked.page).filter { it.isNotBlank() && it != asked.app.name && !(shop && it == site) }.distinct().joinToString("\n") { own(it) }
    val big = when { shop -> own(site.ifBlank { asked.app.name }); names.isEmpty() -> ""; calls -> list; else -> words.getString(S.bubble_to, list) }
    val line = when {
        numbers.isNotBlank() || names.isNotEmpty() && where.isNotBlank() ->
            listOf(big, numbers, app, where).filter { it.isNotBlank() }.joinToString("\n")
        names.isEmpty() -> (listOf(big.ifBlank { app }, if (big.isNotBlank() && big != app) app else "") + where.lines()).filter { it.isNotBlank() }
            .reduceOrNull { a, b -> words.getString(S.bubble_who_app, a, b) }.orEmpty()
        calls -> words.getString(S.bubble_who_app, list, app)
        else -> words.getString(S.bubble_to_app, list, app)
    }

    // Isolate each field, including the separator with its label, from the direction of the surrounding page.
    fun field(value: String) = "\u2068$value\u2069"
    val paper = buildList {
        asked.boxes.filter { it.text.isNotBlank() }.forEach { add(Bit(if (it.box.isBlank()) own(it.text) else field(words.getString(S.bubble_box, it.box, field(it.text))))) }
        if (asked.body.isNotBlank()) add(Bit(words.getString(S.bubble_quote, asked.body), Bit.Kind.TEXT))
        asked.things.forEach { add(Bit(it)) }
        asked.says.forEach { add(Bit(it)) }
        asked.total?.let { add(Bit(words.getString(S.bubble_total_is, own(it.toString())), Bit.Kind.TOTAL)) }
        // Several prices on the page, or none: it may cost something, and nobody could say what.
        if (asked.deed == Deed.PRESS && asked.total == null) {
            val more = (asked.things + asked.says).filter { it !in sentence }
            clear()
            add(Bit(sentence, Bit.Kind.TEXT)); more.forEach { add(Bit(it)) }
        }
        if (asked.forever) add(Bit(words.getString(S.bubble_forever), Bit.Kind.FOREVER))
    }
    return Told(title, big, numbers, app, asked.app.pack, where, shop && site.isBlank(), line, paper)
}

/** Why there is no yes, and what to do instead. The same as [Asked.byHand], in the phone's language. */
internal fun reasons(context: Context, asked: Asked): Pair<List<String>, String> {
    val words = context.resources
    if (asked.deed == Deed.PRESS) return listOf(words.getString(S.core_asked_what_press)) to ""
    val why = asked.unknown.sorted().map {
        when (it) {
            Part.WHO -> words.getString(if (asked.deed == Deed.CALL) S.bubble_cant_call else S.bubble_cant_who)
            Part.WHICH -> words.getString(S.bubble_cant_which, own(asked.to.first().name))
            Part.WHAT -> words.getString(S.bubble_cant_what)
            Part.TOTAL -> words.getString(S.bubble_cant_total)
        }
    }.ifEmpty { listOf(words.getString(S.bubble_cant_what)) }
    val app = asked.app.name
    return why to when {
        app.isBlank() -> words.getString(S.bubble_check_here)
        asked.word.isBlank() || asked.how == How.ENTER -> words.getString(S.bubble_check_do, own(app))
        else -> words.getString(S.bubble_check_press, own(app), own(asked.word))
    }
}

internal fun finishing(context: Context, asked: Asked?): String = asked?.app?.name?.ifBlank { null }?.let { context.getString(S.bubble_finish_in, own(it)) } ?: context.getString(S.bubble_finish_here)
