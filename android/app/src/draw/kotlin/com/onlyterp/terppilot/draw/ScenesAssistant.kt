package com.onlyterp.terppilot.draw

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.*
import com.onlyterp.terppilot.ui.*
import terp.core.Event
import terp.core.Outcome
import terp.core.Status
import terp.core.View
import terp.core.View.Mode

private val routines = listOf("Morning", "Bedtime", "Work")
private fun window(view: View = View(), ready: Boolean = true, bubble: Boolean = true, ears: Boolean = true, names: List<String>? = routines, draft: String? = null, reviewing: Boolean = false, asked: String? = null, shut: Boolean = false): @Composable () -> Unit = {
    Dressed(Terp.here.look.all) {
        Box(Modifier.fillMaxSize().background(tones.canvas)) {
            Column(Modifier.fillMaxSize().padding(24.dp), Arrangement.spacedBy(20.dp)) {
                repeat(6) { i ->
                    Box(Modifier.align(if (i % 2 == 0) Alignment.Start else Alignment.End).fillMaxWidth(if (i % 3 == 0) .72f else .5f)
                        .height(56.dp).background(if (i % 2 == 0) tones.panel else tones.chosen, cardShape))
                }
            }
            AssistantCard(view, ready, bubble, ears, names, draft, {}, reviewing, {}, {}, asked, shut) { _, _ -> }
        }
    }
}

private fun setting(held: Boolean?, samsung: Boolean, button: Boolean? = null): @Composable () -> Unit = {
    val scope = rememberCoroutineScope()
    val ui = remember { Pages(Terp.here, mutableStateOf(listOf(Place(Page.Bubble).toString())), scope) }
    Dressed(ui.app.look.all) {
        Sheet(ui, ui.app.getString(com.onlyterp.terppilot.R.string.settings_bubble_preview)) { AssistantSetting(held, button, samsung) {} }
    }
}

internal val assistantScenes = listOf(
    Scene("AssistReady", Page.Home, alone = window()),
    Scene("AssistEmpty", Page.Home, alone = window(names = emptyList())),
    Scene("AssistLong", Page.Home, alone = window(names = listOf("Getting ready for tomorrow morning", "Gutenachtgeschichte", "Home"))),
    Scene("AssistDamaged", Page.Home, alone = window(names = null)),
    Scene("AssistOff", Page.Home, alone = window(bubble = false)),
    Scene("AssistNoEars", Page.Home, alone = window(ears = false)),
    Scene("AssistSetup", Page.Home, alone = window(ready = false)),
    Scene("AssistTyping", Page.Home, alone = window(draft = "")),
    Scene("AssistTyped", Page.Home, alone = window(draft = "Text Priya that I’m running late")),
    Scene("AssistMultiline", Page.Home, alone = window(draft = "Text Priya\nI’m running late")),
    Scene("AssistAnswer", Page.Home, alone = window(draft = "Tom Reed", asked = "Which Tom do you mean, Tom Reed or Tom from the football club?")),
    Scene("AssistMuted", Page.Home, alone = window(shut = true)),
    Scene("AssistTypingLong", Page.Home, alone = window(draft = fullDraft)),
    Scene("AssistReview", Page.Home, alone = window(draft = fullDraft, reviewing = true)),
    Scene("AssistListening", Page.Home, alone = window(View(Mode.LISTENING, "Text Priya"))),
    Scene("AssistReader", Page.Home, alone = {
        var view by remember { mutableStateOf(View(Mode.LISTENING)) }
        LaunchedEffect(Unit) { view = View(Mode.DONE, outcome = Outcome(Status.ERROR, "Your screen reader is still speaking.")) }
        window(view)()
    }),
    Scene("AssistWorking", Page.Home, alone = window(View(Mode.WORKING, "Text Priya that I’m running late", steps = listOf(Event.Did("Opened Messages"))))),
    Scene("AssistWaiting", Page.Home, alone = window(View(Mode.ASKING, question = "Send to Priya?"))),
    Scene("AssistSamsung", Page.Home, alone = setting(false, true)),
    Scene("AssistChosen", Page.Home, alone = setting(true, false)),
    Scene("AssistUnknown", Page.Home, alone = setting(null, false)),
    Scene("AssistNeither", Page.Home, alone = setting(false, false, false)),
    Scene("AssistNoButton", Page.Home, alone = setting(true, false, false)),
    Scene("AssistBoth", Page.Home, alone = setting(true, false, true)),
    Scene("AssistBubble", Page.Bubble),
)
