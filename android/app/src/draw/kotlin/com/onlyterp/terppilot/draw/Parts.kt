package com.onlyterp.terppilot.draw

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.kit.*

@Composable private fun Sheet(content: @Composable ColumnScope.() -> Unit) = Dressed {
    Column(Modifier.fillMaxSize().background(tones.canvas).safeDrawingPadding().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp), content = content)
}

@Composable internal fun Parts() = Sheet {
    Big("What should I do?")
    Notice("The microphone is off", "You can type, but not talk.", "Turn on")
    Notice("This list can’t be read", "TerpPilot doesn’t look into any app until this is fixed.", "Try again", failed = true)
    Group("What TerpPilot does")
    Rows({ Line("Thinking", "No brain yet", R.drawable.s_brain) {} }, { Line("Bubble", "Right side · Medium", R.drawable.s_bubble) {} },
        { Line("Permissions", "Microphone off", R.drawable.s_key, care = true) {} }, { Line("Help and about", sign = R.drawable.s_help) {} })
    Press("Get started", Kind.MAIN) {}
    Press("I’d rather type", sign = R.drawable.s_keyboard) {}
    Press("Not a Samsung phone?", Kind.PLAIN) {}
}

@Composable internal fun PartsMore() = Sheet {
    Rows({ Toggle("Answer out loud", true, "Answers and questions are read to you.", R.drawable.s_speaker) {} }, { Toggle("Small sounds", false, sign = R.drawable.s_bell) {} }, { Toggle("Wallpaper colours", false, "Needs Android 12 or later.", R.drawable.s_sun, enabled = false) {} })
    Segments(listOf(1 to "Small", 2 to "Medium", 3 to "Large"), 2) {}
    ChoiceCard("No brain for now", "Best to start with. Free. Nothing leaves this phone.", true) {}
    ChoiceCard("Claude", "From Anthropic. Needs a key. You pay for use.", false) {}
    Entry("Address", "", {}, hint = "http://192.168.1.20:8080/v1")
    Entry("Address", "home:8080", {}, spoken = "Address with error", wrong = "No answer from this address. Is the server on, and is the phone in the same network?")
    Entry("Search settings", "", {}, named = false, sign = R.drawable.s_search, shape = searchShape)
    Chips { Chip("Morning check", R.drawable.s_repeat) {}; Chip("Bedtime", R.drawable.s_repeat) {}; Chip("Done", on = true) {} }
    Pair(first = { Press("Done", Kind.MAIN, it.namedFor("Done", "confirm"), R.drawable.s_check) {} }, second = { Press("Cancel", modifier = it, sign = R.drawable.s_close) {} })
    Press("Yes, send", Kind.ASK, Modifier.align(Alignment.End), R.drawable.s_send) {}
    LivingBars()
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) { Mark(56.dp); Turning(tones.green); RoundPress(R.drawable.s_play, "Run") {} }
}
