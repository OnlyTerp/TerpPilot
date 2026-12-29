package com.onlyterp.terppilot.ui

import androidx.compose.foundation.layout.BoxWithConstraintsScope
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.OffsetMapping
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.kit.*

private const val BREAK = '\u200B'
private const val POINTS = "./:_-@"

/** Where an address or the name of a model may go on in the next line: behind its punctuation. */
private fun breaks(text: String): List<Int> {
    val start = text.indexOf("://").let { if (it < 0) 0 else it + 3 }
    val end = text.indexOfAny(charArrayOf('/', ':', '?', '#'), start).let { if (it < 0) text.length else it }
    val last = text.lastIndexOf('.', end - 1)
    // One or two characters by themselves in a line look like a mistake.
    return (1..text.length - 3).filter { it - 1 != last && text[it - 1] in POINTS && text[it] !in POINTS }
}

/** Only in labels. Keep the exact address for editing, keys, requests and copying. */
internal fun addressLabel(address: String) = "\u2066" + StringBuilder(address).apply { breaks(address).asReversed().forEach { insert(it, BREAK) } } + "\u2069"

/** An arrow never ends a line: it goes along into the next one, where the address begins. */
internal fun String.pointed() = replace(late, "\n→\u00A0")
private val late = Regex("[ \u00A0]?→[ \u00A0]?\n")

private val arrow = Regex("[ \u00A0]?([→←])[ \u00A0\n]*")

/** The arrow and the one it leads to stand in one line. What has no room behind the words before it begins a new one. */
@Composable internal fun BoxWithConstraintsScope.pointed(text: String, style: TextStyle): String {
    val ruler = rememberTextMeasurer()
    val lines = mutableListOf(text.substringBefore(arrow.find(text)?.value ?: return text))
    val signs = arrow.findAll(text).map { it.groupValues[1] }.toList()
    text.split(arrow).drop(1).forEachIndexed { i, to ->
        val next = "${signs[i]}\u00A0$to"
        if (ruler.measure("${lines.last()} $next", style, softWrap = false).size.width <= constraints.maxWidth) lines[lines.lastIndex] += " $next" else lines += next
    }
    return lines.joinToString("\n")
}

/** Inside a sentence: it only goes on in the next line if it is longer than a line. Use the row’s actual width where it is known. */
@Composable internal fun addressText(address: String, available: Dp? = null, inline: Boolean = false): String {
    val ruler = rememberTextMeasurer()
    val room = available ?: (minOf(LocalConfiguration.current.screenWidthDp.dp, 412.dp) - 104.dp)
    val wide = with(LocalDensity.current) { ruler.measure(address, Type.button, softWrap = false).size.width.toDp() }
    return if (wide <= room) "\u2066$address\u2069" else if (inline) "\n" + addressLabel(address) else addressLabel(address)
}

/** The same places in a field. What is typed, marked and copied stays exactly as it is. */
internal object Punctuated : VisualTransformation {
    override fun filter(text: AnnotatedString) = divided(text, breaks(text.text), BREAK)
}

internal fun divided(text: AnnotatedString, at: List<Int>, mark: Char): TransformedText {
    val shown = StringBuilder(text.text).apply { at.asReversed().forEach { insert(it, mark) } }.toString()
    val positions = at.mapIndexed { i, index -> index + i }
    return TransformedText(AnnotatedString(shown), object : OffsetMapping {
        override fun originalToTransformed(offset: Int) = offset + at.count { it <= offset }
        override fun transformedToOriginal(offset: Int) = offset - positions.count { it < offset }
    })
}

/** For one line of text that may need several to be seen. */
internal val addressKeys = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false, imeAction = ImeAction.Done)
internal fun String.oneLine() = filterNot { it == '\n' || it == '\r' }

/** An address or a name in full. A long press marks it, and what is copied is exact. [name] is what TalkBack says before it: to TalkBack this is a text, not a field. */
@Composable internal fun Marked(text: String, name: String, modifier: Modifier = Modifier, style: TextStyle = Type.body, color: Color = tones.second) =
    BasicTextField(text, {}, modifier.clearAndSetSemantics { this.text = AnnotatedString("$name, $text") }, readOnly = true,
        textStyle = style.undivided.copy(color = color, textDirection = TextDirection.Ltr, textAlign = if (LocalLayoutDirection.current == LayoutDirection.Rtl) TextAlign.Right else TextAlign.Left),
        visualTransformation = Punctuated)
