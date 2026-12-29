package com.onlyterp.terppilot.draw

import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.Page
import terp.core.*

/** One picture: a page of the app, or the bubble over a made-up chat if there is no [page]. All people and content are invented. */
internal class Scene(
    val name: String,
    val page: Page? = null,
    val connected: Boolean = true,
    val microphone: Boolean = true,
    val settings: Settings.All = usual,
    val view: View = View(),
    /** Only for the bubble: what lies under it, and what somebody does before the picture is taken. */
    val behind: Behind = Behind.CHAT,
    val then: Stage.Hand.() -> Unit = {},
    /** What is saved on the phone before the page opens. */
    val fill: Terp.() -> Unit = {},
    /** What the page is about, such as the name of a routine. */
    val what: String = "",
    val look: terp.core.Look.All = terp.core.Look.All(),
    /** A page that is not in the app: the parts by themselves. */
    val alone: (@androidx.compose.runtime.Composable () -> Unit)? = null,
) { enum class Behind { CHAT, SHOP, LIST } }

private val usual = Settings.All(welcomed = true)

internal val scenes: List<Scene> get() = older + setupScenes + homeScenes + settingsScenes + lookScenes + brainScenes + leavesScenes + listsScenes + widgetsScenes + bubbleScenes + assistantScenes

private val older = listOf(
    Scene("Parts", Page.Home, alone = { Parts() }),
    Scene("PartsMore", Page.Home, alone = { PartsMore() }),
)
