package com.onlyterp.terppilot.bubble

import android.content.Context
import android.graphics.Canvas
import android.graphics.Outline
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.Typeface
import android.view.View
import android.view.ViewOutlineProvider
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import androidx.compose.ui.graphics.toArgb
import com.onlyterp.terppilot.kit.Tones
import terp.core.View as State

internal fun View.dp(n: Int) = (resources.displayMetrics.density * n + .5f).toInt()
private val lime = Tones.lime.toArgb()
private val deep = Tones.deep.toArgb()

/** How the bubble looks and what a screen reader says about it. */
internal data class Dress(
    val name: String, val state: String? = null,
    /** In the colour of the state, or nothing at rest. */
    val ring: Int? = null,
    /** The bars match the ring while a card is open. */
    val bars: Int = lime,
    /** Tucked in: only a tab stays at the edge. */
    val tab: Boolean = false,
    val right: Boolean = true,
    /** What a hold on it does. */
    val hold: String = "",
    /** What a tap does, if the name does not say it. */
    val tap: String = "",
    val edge: Int = Tones.night.edge.toArgb(),
)

/** The five bars, or three of them in a tab. Nothing in it moves by itself, so at rest it costs nothing. */
internal class BubbleButton(context: Context) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }
    var dress = Dress("")
        set(value) {
            if (field == value) return
            val shape = field.tab != value.tab || field.right != value.right
            field = value
            isLongClickable = value.hold.isNotBlank()
            isClickable = isLongClickable || value.tap.isNotBlank()
            if (contentDescription != value.name) contentDescription = value.name
            if (stateDescription != value.state) stateDescription = value.state
            if (shape) { invalidateOutline(); exclude() }
            invalidate()
        }

    init {
        isFocusable = true
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_YES
        filterTouchesWhenObscured = true
        shade()
        outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(view: View, outline: Outline) = if (dress.tab) tab().let { outline.setRoundRect(it, dp(12).toFloat()) } else outline.setOval(0, 0, view.width, view.height)
        }
    }

    private fun tab() = if (dress.right) Rect(width - dp(24), 0, width + dp(12), height) else Rect(-dp(12), 0, dp(24), height)

    // A tap on the tab that slips a little is no "back".
    private fun exclude() { systemGestureExclusionRects = if (dress.tab) listOf(Rect(0, 0, width, height)) else emptyList() }
    override fun onSizeChanged(w: Int, h: Int, oldW: Int, oldH: Int) = exclude()

    /** While a tap does nothing it is no button for a screen reader either. */
    override fun getAccessibilityClassName(): CharSequence = (if (isClickable) Button::class else View::class).java.name

    override fun onInitializeAccessibilityNodeInfo(info: AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(info)
        if (dress.tap.isNotBlank()) info.addAction(AccessibilityNodeInfo.AccessibilityAction(AccessibilityNodeInfo.ACTION_CLICK, dress.tap))
        if (dress.hold.isNotBlank()) info.addAction(AccessibilityNodeInfo.AccessibilityAction(AccessibilityNodeInfo.ACTION_LONG_CLICK, dress.hold))
    }

    override fun drawableStateChanged() {
        super.drawableStateChanged()
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val unit = resources.displayMetrics.density
        paint.style = Paint.Style.FILL
        paint.color = if (isPressed) Tones.night.neutral.toArgb() else deep
        val line = (if (isFocused) 3 else if (dress.ring != null) 2 else 1) * unit
        val edge = if (isFocused) Tones.night.ink.toArgb() else dress.ring ?: dress.edge
        if (dress.tab) {
            val box = tab()
            val round = 12 * unit
            for (part in 0..1) {
                val in2 = if (part == 0) 0f else line / 2
                canvas.drawRoundRect(box.left + in2, box.top + in2, box.right - in2, box.bottom - in2, round, round, paint)
                paint.style = Paint.Style.STROKE; paint.strokeWidth = line; paint.color = edge
            }
            bars(canvas, (if (dress.right) width - dp(12) else dp(12)).toFloat(), height / 2f, 5 * unit, SMALL, unit, 2.5f * unit)
            return
        }
        val half = width / 2f
        canvas.drawCircle(half, half, half - .5f * unit, paint)
        paint.style = Paint.Style.STROKE; paint.strokeWidth = line; paint.color = edge
        canvas.drawCircle(half, half, half - line / 2, paint)
        val part = width * .58f / 60
        bars(canvas, half, half, 11 * part, LARGE, part, 6.5f * part)
    }

    private fun bars(canvas: Canvas, x: Float, y: Float, step: Float, high: FloatArray, unit: Float, line: Float) {
        paint.color = dress.bars
        paint.strokeWidth = line
        high.forEachIndexed { i, h -> (x + (i - (high.size - 1) / 2f) * step).let { canvas.drawLine(it, y - h * unit / 2, it, y + h * unit / 2, paint) } }
    }

    private companion object { val SMALL = floatArrayOf(10f, 20f, 10f); val LARGE = floatArrayOf(8f, 26f, 46f, 26f, 8f) }
}

/** Rings and numbers over the app in front. No finger gets caught in them, and a screen reader doesn't stop there. */
internal class BubbleMarks(context: Context) : View(context) {
    var state = State()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.DEFAULT_BOLD
        textAlign = Paint.Align.CENTER
        textSize = dp(14).toFloat()
    }

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onDraw(canvas: Canvas) {
        val unit = resources.displayMetrics.density
        state.mark?.at?.let { ring(canvas, it, 4 * unit, lime) }
        state.touch?.let { ring(canvas, it.at, 2 * unit, if (it.amber) Tones.night.ask.toArgb() else lime) }
        state.numbers.forEachIndexed { i, box ->
            val text = (i + 1).toString()
            val h = 11 * unit
            val w = maxOf(h, paint.measureText(text) / 2 + 5 * unit)
            val x = box.left.toFloat().coerceAtMost(width - w - unit).coerceAtLeast(w + unit)
            val y = minOf(box.y.toFloat(), box.top + h).coerceAtMost(height - h - unit).coerceAtLeast(h + unit)
            for (tone in intArrayOf(lime, deep)) {
                paint.color = tone
                paint.style = if (tone == deep) Paint.Style.STROKE else Paint.Style.FILL
                paint.strokeWidth = 1.5f * unit
                canvas.drawRoundRect(x - w, y - h, x + w, y + h, 6 * unit, 6 * unit, paint)
            }
            paint.style = Paint.Style.FILL
            canvas.drawText(text, x, y - (paint.ascent() + paint.descent()) / 2, paint)
        }
    }

    /** Lime on white can't be told apart, so there is a thin dark line outside of it. */
    private fun ring(canvas: Canvas, at: terp.core.Box, room: Float, tone: Int) {
        val unit = resources.displayMetrics.density
        paint.style = Paint.Style.STROKE
        for ((far, line, colour) in listOf(Triple(room + 3.5f * unit, unit, deep), Triple(room + 1.5f * unit, 3 * unit, tone))) {
            paint.strokeWidth = line; paint.color = colour
            canvas.drawRoundRect(at.left - far, at.top - far, at.right + far, at.bottom + far, 10 * unit + far, 10 * unit + far, paint)
        }
    }
}
