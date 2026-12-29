package com.onlyterp.terppilot.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource as count
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.R.plurals as P
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.kit.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable internal fun AskingPage(ui: Pages) {
    val apps by produceState<Int?>(null, ui.refresh) {
        value = withContext(Dispatchers.IO) { privateCount(ui.app.closed) }
    }
    Sheet(ui, words(S.settings_asking_rules)) {
        Card(Modifier.found(ui, "asking.rules"), chosen = true, gap = 0.dp) {
            Row(Modifier.padding(bottom = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                if (!large) Sign(D.s_shield, tones.green)
                Text(words(S.settings_yes_rule), Modifier.semantics { heading() }, style = Type.group, color = tones.ink)
            }
            for ((sign, text) in listOf(D.s_send to S.settings_send, D.s_cart to S.settings_buy, D.s_call to S.settings_call,
                    D.s_share to S.settings_share, D.s_download to S.settings_install)) {
                Row(Modifier.heightIn(min = 48.dp).padding(vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (!large) Sign(sign)
                    Body(words(text), color = tones.ink)
                }
                Box(Modifier.padding(start = if (!large && text != S.settings_install) 36.dp else 0.dp).fillMaxWidth().height(1.dp).background(tones.hairline))
            }
            Body(words(S.settings_fixed), Modifier.padding(top = 12.dp), tones.ink)
            Body(words(S.settings_rule_limit), Modifier.padding(top = 8.dp), tones.ink)
        }
        Column(Modifier.found(ui, "asking.yes"), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Group(words(S.settings_asking_yes))
            Body(words(S.settings_explain), color = tones.ink)
        }
        Rows({
            Line(words(S.settings_asking_private), apps?.let { privateApps(it) },
                D.s_lock, broken = apps == -1, modifier = Modifier.found(ui, "asking.private")) { ui.open(Page.Private) }
        }, { Line(words(S.settings_leaves_requests), sign = D.s_out) { ui.open(Page.Leaves) } })
    }
}

/** TerpPilot knows some private apps by itself. This is about those that the person chose. */
@Composable internal fun privateApps(number: Int) = when {
    number < 0 -> words(S.settings_private_damaged)
    number == 0 -> words(S.settings_private_none)
    else -> count(P.settings_private_added, number, number)
}

internal fun privateCount(closed: terp.core.Closed): Int =
    if (closed.damaged) -1 else closed.all.count { it.pack != null || '.' !in it.name }
