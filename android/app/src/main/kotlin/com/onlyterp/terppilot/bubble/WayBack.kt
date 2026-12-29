package com.onlyterp.terppilot.bubble

import android.accessibilityservice.AccessibilityService
import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityManager
import android.view.accessibility.AccessibilityWindowInfo
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.compose.ui.graphics.toArgb
import com.onlyterp.terppilot.R
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Tones
import com.onlyterp.terppilot.kit.wantsContrast
import com.onlyterp.terppilot.spoken
import com.onlyterp.terppilot.ui.At
import com.onlyterp.terppilot.ui.CONNECT
import com.onlyterp.terppilot.ui.MainActivity
import kotlinx.coroutines.*

/** The way back into the first start: the moment the service is on, a card lies over Android's own page. It only comes if step 2 sent the person there, only over the
 * settings and never over a question of Android's, and it never jumps by itself. The service calls [show] when it is connected and [hide] when it ends, both on the main thread. */
internal class WayBack(private val service: AccessibilityService) {
    private val windows = service.getSystemService(WindowManager::class.java)
    private val keyguard = service.getSystemService(KeyguardManager::class.java)
    private var card: View? = null
    private var watch: Job? = null

    fun show() {
        if (watch != null || !wanted()) return
        val time = service.getSystemService(AccessibilityManager::class.java).getRecommendedTimeoutMillis(90_000, AccessibilityManager.FLAG_CONTENT_TEXT or AccessibilityManager.FLAG_CONTENT_CONTROLS)
        watch = CoroutineScope(Dispatchers.Main).launch {
            try {
                withTimeoutOrNull(time.toLong()) {
                    while (wanted()) {
                        if (keyguard.isKeyguardLocked || !free(service.windows)) remove() else add()
                        delay(300)
                    }
                }
            } finally { remove() }
        }
    }

    fun hide() { watch?.cancel(); watch = null; remove() }

    private fun wanted() = At.of(Terp.here.look.all.step).let { it.away && it.step == CONNECT }

    private val settings by lazy { Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).resolveActivity(service.packageManager)?.packageName }

    /** Android's settings are in front, and no question lies over them. Only the order, the place and the app of the windows count, nothing in them is read. */
    private fun free(all: List<AccessibilityWindowInfo>): Boolean {
        val top = all.sortedByDescending { it.layer }.firstOrNull { it.isFocused && it.type != AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY } ?: return false
        if (top.type != AccessibilityWindowInfo.TYPE_APPLICATION || top.parent != null) return false
        val place = Rect().also(top::getBoundsInScreen)
        val below = all.any { it.type == AccessibilityWindowInfo.TYPE_APPLICATION && it.layer < top.layer && Rect.intersects(place, Rect().also(it::getBoundsInScreen)) }
        return !below && top.root?.packageName == settings
    }

    private fun add() {
        if (card != null) return
        val made = WayBackCard(service.spoken(), Terp.here.look.all.strong || wantsContrast(service)) {
            hide()
            service.startActivity(Intent(service, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }
        val metrics = windows.currentWindowMetrics
        val free = metrics.windowInsets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
        val gap = made.dp(12)
        // Without the focus: "back" and the keys stay with Android's page.
        val params = LayoutParams(minOf(made.dp(400), metrics.bounds.width() - free.left - free.right - 2 * gap), LayoutParams.WRAP_CONTENT, LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            LayoutParams.FLAG_NOT_FOCUSABLE or LayoutParams.FLAG_NOT_TOUCH_MODAL or LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT).apply {
            gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            y = free.bottom + gap
            setFitInsetsTypes(0)
            title = service.getString(R.string.app_name)
        }
        try { windows.addView(made, params); card = made } catch (_: WindowManager.BadTokenException) { }    // The service ended in between.
    }

    private fun remove() { card?.let { if (it.parent != null) windows.removeViewImmediate(it) }; card = null }
}

@SuppressLint("ViewConstructor")
internal class WayBackCard(context: Context, strong: Boolean = false, back: () -> Unit) : LinearLayout(context) {
    // Dark whatever Android's page is like, with the same decision on contrast as the bubble.
    private val look = if (strong) Tones.strong(Tones.night) else Tones.night
    fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun shape(fill: Int, corner: Int, edge: Int? = null) = GradientDrawable().apply { setColor(fill); cornerRadius = dp(corner).toFloat(); edge?.let { setStroke(dp(1), it) } }

    init {
        orientation = VERTICAL
        background = shape(look.canvas.toArgb(), 24, look.edge.toArgb())
        setPadding(dp(20), dp(16), dp(20), dp(20))
        shade()
        accessibilityPaneTitle = context.getString(R.string.setup_back_connected)
        val row = LinearLayout(context).apply { gravity = Gravity.CENTER_VERTICAL }
        if (resources.configuration.fontScale < 1.8f) row.addView(ImageView(context).apply {
            setImageResource(R.drawable.s_check)
            imageTintList = ColorStateList.valueOf(look.onAction.toArgb())
            background = shape(look.action.toArgb(), 18)
            setPadding(dp(7), dp(7), dp(7), dp(7))
            importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
        }, LayoutParams(dp(36), dp(36)).apply { marginEnd = dp(12) })
        row.addView(TextView(context).apply {
            text = context.getString(R.string.setup_back_connected)
            textSize = 18f
            typeface = Typeface.create(Typeface.DEFAULT, 500, false)
            setTextColor(look.ink.toArgb())
        }, LayoutParams(0, LayoutParams.WRAP_CONTENT, 1f))
        addView(row, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
        addView(Button(context).apply {
            text = context.getString(R.string.setup_back)
            textSize = 16f
            isAllCaps = false
            typeface = Typeface.create(Typeface.DEFAULT, 600, false)
            setTextColor(look.onAction.toArgb())
            stateListAnimator = null
            background = RippleDrawable(ColorStateList.valueOf(look.onAction.copy(.2f).toArgb()), shape(look.action.toArgb(), 28), null)
            minHeight = dp(56)
            minimumHeight = dp(56)
            setPadding(dp(20), dp(8), dp(20), dp(8))
            setOnClickListener { back() }
        }, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply { topMargin = dp(16) })
    }
}
