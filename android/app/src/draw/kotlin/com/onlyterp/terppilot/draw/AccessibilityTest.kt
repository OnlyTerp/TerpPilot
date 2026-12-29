package com.onlyterp.terppilot.draw

import android.view.View
import android.widget.EditText
import android.widget.TextView
import androidx.compose.ui.platform.ViewRootForTest
import androidx.compose.ui.semantics.*
import com.onlyterp.terppilot.ui.Page
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class AccessibilityTest {
    @Test fun everyScene() {
        val errors = mutableSetOf<String>()
        for (scene in scenes) {
            val drawing = Stage.draw(scene, Look(dpi = 160, text = .85f)) { windows ->
                val names = mutableSetOf<String>()
                var heading = false
                fun fault(reason: String) { errors += "${scene.name}: $reason" }
                fun control(name: String, role: Boolean, field: Boolean, width: Int, height: Int) {
                    if (name.isBlank()) fault(if (field) "unnamed field" else "unnamed control")
                    else if (!names.add(name.trim().lowercase())) fault("duplicate $name")
                    if (!field && !role) fault("no role for $name")
                    if (width < 48 || height < 48) fault("$width x $height $name")
                }
                for (view in windows.flatMap { it.all() }) {
                    if (view is ViewRootForTest) {
                        for (node in view.semanticsOwner.getAllSemanticsNodes(mergingEnabled = true)) {
                            val config = node.config
                            if (SemanticsProperties.Heading in config) heading = true
                            val field = SemanticsActions.SetText in config
                            if (!field && SemanticsActions.OnClick !in config) continue
                            val name = config.getOrNull(SemanticsProperties.ContentDescription)?.joinToString()
                                ?: if (field) "" else config.getOrNull(SemanticsProperties.Text)?.joinToString { it.text }.orEmpty()
                            control(name, SemanticsProperties.Role in config, field, node.size.width, node.size.height)
                        }
                    } else if (scene.page == null && view.isShown && view.isImportantForAccessibility && (view.isClickable || view is EditText)) {
                        val name = view.contentDescription ?: if (view is EditText) view.hint else (view as? TextView)?.text
                        control(name?.toString().orEmpty(), view.accessibilityClassName != View::class.java.name, view is EditText, view.width, view.height)
                    }
                }
                // Launcher illustrations, the Way Back overlay and a sheet of loose controls have no page title.
                val preview = scene in widgetsScenes && scene.page == Page.Home && names.isEmpty()
                if (scene.page != null && !heading && !preview && scene.name !in setOf("SetupWayBack", "SetupWayBackStrong", "PartsMore")) fault("no heading")
                if (scene.name == "ListsEmpty" && names.none { "morning check" in it }) fault("empty routines never finished loading")
                if (scene.name == "PartsMore" && names.none { it.startsWith("answer out loud") }) fault("component samples were not composed")
            }
            drawing.first.recycle()
            drawing.whole?.recycle()
        }
        assertTrue(errors.joinToString("\n"), errors.isEmpty())
    }
}
