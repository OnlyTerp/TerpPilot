package com.onlyterp.terppilot.draw

import android.content.Intent
import android.os.Bundle
import android.view.inspector.WindowInspector
import androidx.activity.ComponentActivity
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.AnnotatedString
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.ui.MainActivity
import com.onlyterp.terppilot.ui.Page
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import org.robolectric.Robolectric
import org.robolectric.android.controller.ActivityController
import org.robolectric.shadows.ShadowLooper
import terp.core.Session
import terp.core.View
import terp.core.View.Mode

/** Somebody who uses the real app: taps, types, turns the phone, and comes back after Android ended it. */
internal class Acting<T : ComponentActivity>(private val kind: Class<T>, private val intent: Intent) {
    val app get() = Terp.here
    var control: ActivityController<T> = Robolectric.buildActivity(kind, intent).setup()
        private set
    init { settle() }

    fun settle(times: Int = 3) = repeat(times) { Stage.settle(true); WindowInspector.getGlobalWindowViews().forEach { if (it.width > 0) Stage.shot(it).recycle() } }
    fun nodes() = WindowInspector.getGlobalWindowViews().flatMap { it.all() }.filterIsInstance<ViewRootForTest>()
        .flatMap { it.semanticsOwner.getAllSemanticsNodes(false) }.filter { it.layoutInfo.isPlaced }
    fun says(text: String) = nodes().firstOrNull { node -> node.config.getOrNull(SemanticsProperties.Text)?.any { it.text == text } == true || node.config.getOrNull(SemanticsProperties.ContentDescription)?.contains(text) == true }
    fun says(id: Int) = says(app.getString(id))
    fun wait(text: String): SemanticsNode { repeat(12) { says(text)?.let { return it }; settle(1) }; error("no $text among ${texts()}") }
    fun wait(id: Int) = wait(app.getString(id))
    fun texts() = nodes().flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } }
    fun button(text: String) = generateSequence(wait(text)) { it.parent }.first { SemanticsActions.OnClick in it.config }
    fun tap(text: String) { button(text).config[SemanticsActions.OnClick].action!!(); settle() }
    fun tap(id: Int) = tap(app.getString(id))
    fun fields() = nodes().filter { SemanticsActions.SetText in it.config }
    /** What stands in the fields, from the top, without the places where an address may break. */
    fun typed() = fields().map { it.config[SemanticsProperties.EditableText].text.replace("\u200B", "") }
    fun type(text: String, at: Int = 0) { fields()[at].config[SemanticsActions.SetText].action!!(AnnotatedString(text)); settle() }
    fun back() { control.get().onBackPressedDispatcher.onBackPressed(); settle() }

    fun turn() { control.recreate(); settle() }
    /** Android ends the app while another one is in front. Only what it saves comes back. */
    fun ended() {
        val saved = Bundle()
        control.pause().stop().saveInstanceState(saved).destroy()
        control = Robolectric.buildActivity(kind, intent).setup(saved)
        settle()
    }
    fun close() { control.pause().stop().destroy(); Stage.settle() }

    companion object {
        fun page(page: Page, what: String = "") = Acting(MainActivity::class.java, Intent().putExtra(MainActivity.PAGE, page.name).putExtra(MainActivity.WHAT, what))

        private fun field(name: String) = Session::class.java.getDeclaredField(name).apply { isAccessible = true }
        /** A slow request runs, which nothing here lets end. */
        fun run(on: Boolean = true) {
            val session = Terp.here.session
            field("work").set(session, if (on) Job() else null)
            @Suppress("UNCHECKED_CAST") (field("display").get(session) as MutableStateFlow<View>).value = if (on) View(Mode.WORKING, "Look up when the museum opens", run = 7) else View()
            ShadowLooper.idleMainLooper()
        }
    }
}
