package com.onlyterp.terppilot.kit

import android.view.accessibility.AccessibilityManager
import androidx.compose.foundation.border
import androidx.compose.foundation.focusable
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.InputModeManager
import androidx.compose.ui.input.key.*
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeoutOrNull

/** The corners of a row in a card: the first and the last one are as round as the card, so that the frame of the keyboard isn't cut there. */
internal val LocalFrame = staticCompositionLocalOf<Shape> { RectangleShape }

/** Draw inside the target. Moving focus must never reflow the page. */
internal fun Modifier.keyFrame(shape: Shape? = null, ink: Color? = null) = composed {
    var focused by remember { mutableStateOf(false) }
    onFocusChanged { focused = it.isFocused }.then(
        if (focused && LocalInputModeManager.current.inputMode == InputMode.Keyboard) Modifier.border(3.dp, ink ?: tones.ink, shape ?: LocalFrame.current)
        else Modifier)
}

@Composable internal fun questionFocus(): Modifier {
    val focus = remember { FocusRequester() }
    val input = LocalInputModeManager.current
    LaunchedEffect(Unit) {
        if (input.inputMode != InputMode.Keyboard) delay(400)
        focus.requestFocus()
    }
    return Modifier.focusRequester(focus).keyFrame().focusable().semantics { heading() }
}

/** Does the phone still wait for the screen reader before it listens? */
@Composable internal fun notYet(): Boolean = Terp.here.ears.waiting.collectAsState().value

/** Does somebody go by what a screen reader says under the finger? */
internal fun reads() = Terp.here.getSystemService(AccessibilityManager::class.java).isTouchExplorationEnabled

/** Where the focus goes when what had it is gone. */
internal class Landing(private val input: InputModeManager) {
    private val focus = FocusRequester()
    private var button by mutableStateOf<LayoutCoordinates?>(null)
    private var ready by mutableStateOf(false)
    val here get() = Modifier.onGloballyPositioned { button = it }.focusRequester(focus).then(if (ready) Modifier.focusable() else Modifier)

    suspend fun take() {
        withFrameNanos { }
        // It may have been away with its bar, and then it is only there a little later.
        if (withTimeoutOrNull(1000) { snapshotFlow { button }.first { it?.isAttached == true } } == null) return
        if (input.inputMode != InputMode.Keyboard && reads()) {
            // After a touch a button takes no focus by itself. And TalkBack goes to the top of a new page first.
            ready = true
            delay(400)
        }
        if (button?.isAttached == true) focus.requestFocus()
    }
}

@Composable internal fun landing(): Landing {
    val input = LocalInputModeManager.current
    return remember(input) { Landing(input) }
}

@Composable internal fun returnToButton(open: Boolean): Modifier {
    val landing = landing()
    var wasOpen by remember { mutableStateOf(false) }
    LaunchedEffect(open) {
        if (!open && wasOpen) landing.take()
        wasOpen = open
    }
    return landing.here
}

/** What was tapped is gone, and TalkBack would start again at the top. Once it is [now], it goes on here. Nothing moves for anybody else. */
@Composable internal fun landsHere(now: Boolean, done: () -> Unit): Modifier {
    val landing = landing()
    LaunchedEffect(now) {
        if (!now) return@LaunchedEffect
        if (reads()) landing.take()
        done()
    }
    return landing.here
}

/** Settings shows how many a search found. Other lists only get shorter, and nobody hears that. So it stands there while a screen reader runs. */
@Composable internal fun Results(found: Int, searched: Boolean) {
    if (searched && found > 0 && reads()) Body(pluralStringResource(R.plurals.settings_results, found, found), Modifier.semantics { liveRegion = LiveRegionMode.Polite })
}

internal fun Modifier.tabOut() = composed {
    val focus = LocalFocusManager.current
    onPreviewKeyEvent {
        if (it.key != Key.Tab) false
        else {
            if (it.type == KeyEventType.KeyDown) focus.moveFocus(if (it.isShiftPressed) FocusDirection.Previous else FocusDirection.Next)
            true
        }
    }
}

@Composable internal fun Modifier.namedFor(action: String, item: String): Modifier {
    val name = stringResource(R.string.lists_app_detail, action, item)
    return semantics { contentDescription = name }
}
