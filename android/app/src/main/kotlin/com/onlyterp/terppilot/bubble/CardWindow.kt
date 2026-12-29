package com.onlyterp.terppilot.bubble

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.widget.FrameLayout
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import com.onlyterp.terppilot.kit.Tones
import terp.core.Box

/** The view of a window that shows a card. Compose needs somebody who says that it is alive: a service doesn't, so this does until [close].
 * The window can go away for a moment, for a picture or a gesture, and come back as it was. */
@SuppressLint("ViewConstructor")
internal class CardWindow(context: Context, val card: Card, asks: Boolean, tones: Tones, content: @Composable () -> Unit) : FrameLayout(context), LifecycleOwner, SavedStateRegistryOwner {
    private val life = LifecycleRegistry(this)
    private val saved = SavedStateRegistryController.create(this).apply { performRestore(null) }
    override val lifecycle: Lifecycle get() = life
    override val savedStateRegistry get() = saved.savedStateRegistry

    /** Each touch, before anything in the card gets it. false: the card doesn't get it at all. */
    var touched: (MotionEvent) -> Boolean = { true }
    var back: (() -> Unit)? = null
    var focused: () -> Unit = {}
    var readerInside: () -> Boolean = { false }
    private var called: Any? = null

    init {
        setViewTreeLifecycleOwner(this)
        setViewTreeSavedStateRegistryOwner(this)
        val unit = resources.displayMetrics.density
        // The shadow of a window follows its outline, and Android makes room for it that takes no touches.
        background = GradientDrawable().apply {
            setColor(tones.canvas.toArgb())
            cornerRadius = CORNER * unit
            setStroke(((if (asks) 2 else 1) * unit).toInt(), (if (asks) tones.ask else tones.edge).toArgb())
        }
        isAccessibilityHeading = asks
        clipToOutline = true
        shade()
        addView(ComposeView(context).apply { setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed); setContent(content) }, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
        life.currentState = Lifecycle.State.CREATED
    }

    override fun onAttachedToWindow() {
        to(Lifecycle.State.RESUMED)
        super.onAttachedToWindow()
        // From Android 13 on the key for "back" no longer comes to apps that are made for 16.
        if (back != null && Build.VERSION.SDK_INT >= 33) called = OnBackInvokedCallback { back?.invoke() }.also {
            findOnBackInvokedDispatcher()?.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, it)
        }
    }

    override fun onDetachedFromWindow() {
        if (Build.VERSION.SDK_INT >= 33) (called as OnBackInvokedCallback?)?.let { findOnBackInvokedDispatcher()?.unregisterOnBackInvokedCallback(it) }
        called = null
        super.onDetachedFromWindow()
        to(Lifecycle.State.CREATED)
    }

    /** For good. Android may take the window away only after that. */
    fun close() = to(Lifecycle.State.DESTROYED)

    private fun to(state: Lifecycle.State) { if (life.currentState != Lifecycle.State.DESTROYED) life.currentState = state }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (back == null || event.keyCode != KeyEvent.KEYCODE_BACK && event.keyCode != KeyEvent.KEYCODE_ESCAPE) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP && !event.isCanceled) back?.invoke()
        return true
    }

    /** When the finger came down whose touch is being worked on just now. */
    var finger: Long? = null
        private set

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        if (!touched(event)) return true
        finger = event.downTime
        return try { super.dispatchTouchEvent(event) } finally { finger = null }
    }

    override fun onWindowFocusChanged(focus: Boolean) {
        super.onWindowFocusChanged(focus)
        if (focus) focused()
    }

    fun hideKeys() { windowInsetsController?.hide(WindowInsets.Type.ime()) }

    /** Where it is on the screen. */
    val place: Box get() = IntArray(2).also(::getLocationOnScreen).let { Box(it[0], it[1], it[0] + width, it[1] + height) }

    companion object { const val CORNER = 24; const val SHADOW = 6; const val ROOM = 20
        /** Softer than Android's own. */
        const val SHADE = 0x55000000
    }
}

/** The shadow of one of our windows. Android makes room for it while it puts the window up: twice the height of the view. The part that falls down needs more and would end in a straight line.
 * So the view stands higher until the room is made. More room than that would only make the black area larger that a picture of the screen shows instead of a question. */
internal fun View.shade() {
    val unit = resources.displayMetrics.density
    outlineSpotShadowColor = CardWindow.SHADE
    elevation = CardWindow.ROOM / 2f * unit
    addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
        override fun onViewAttachedToWindow(view: View) { elevation = CardWindow.SHADOW * unit }
        override fun onViewDetachedFromWindow(view: View) { elevation = CardWindow.ROOM / 2f * unit }
    })
}

/** Something that one of our windows was touched with, while another one lies over it. */
internal val MotionEvent.obscured get() = flags and (MotionEvent.FLAG_WINDOW_IS_OBSCURED or MotionEvent.FLAG_WINDOW_IS_PARTIALLY_OBSCURED) != 0
