package com.onlyterp.terppilot.ui

import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.lifecycle.Lifecycle.Event.ON_STOP
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.LifecycleResumeEffect
import com.onlyterp.terppilot.hands.Hands
import com.onlyterp.terppilot.hands.Own
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeoutOrNull

/** Before Android asks something in a sheet of its own: the bubble steps aside until this page has the focus again or is left. */
@Composable internal fun rememberAside(): () -> Unit {
    val window = LocalWindowInfo.current
    var aside by remember { mutableStateOf<Hands?>(null) }
    fun back() { aside?.conceal(false); aside = null }
    DisposableEffect(Unit) { onDispose { back() } }
    LifecycleEventEffect(ON_STOP) { back() }
    LaunchedEffect(aside) {
        if (aside == null) return@LaunchedEffect
        // Some phones show no sheet at all.
        withTimeoutOrNull(3000) { snapshotFlow { window.isWindowFocused }.first { !it } }
        snapshotFlow { window.isWindowFocused }.first { it }
        back()
    }
    return { back(); aside = Hands.live?.also { it.conceal(true) } }
}

/** As long as this page is in front, the bubble stays away. Any other app has it. */
@Composable internal fun WithoutBubble(connected: Boolean) = LifecycleResumeEffect(connected) {
    val hands = Hands.live?.also { it.conceal(true) }
    onPauseOrDispose { hands?.conceal(false) }
}

/** Tells the bubble what of TerpPilot is in front. Under the open [menu] nobody sees or hears what Home shows. */
@Composable internal fun OwnPage(page: Page, connected: Boolean, menu: Boolean) {
    // The first start shows it. Its own settings have a picture of it.
    val own = when (page) { Page.Home -> if (menu) Own.PAGE else Own.HOME; Page.Setup -> Own.NO; else -> Own.PAGE }
    OwnWindow(own, connected)
}

/** The same for a small window of its own. */
@Composable internal fun OwnWindow(own: Own = Own.PAGE, connected: Boolean = Hands.connected.collectAsState().value) = LifecycleResumeEffect(own, connected) {
    val hands = Hands.live?.also { it.own = own }
    onPauseOrDispose { hands?.own = Own.NO }
}
