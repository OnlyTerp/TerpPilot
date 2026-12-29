package com.onlyterp.terppilot.hands

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Bitmap
import android.graphics.Path
import android.graphics.Rect
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.ViewConfiguration
import android.view.accessibility.AccessibilityWindowInfo as Window
import com.onlyterp.terppilot.services.PhoneText
import kotlinx.coroutines.*
import terp.core.Halt
import terp.core.Line
import terp.core.Trouble
import terp.core.Unsure
import java.io.ByteArrayOutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume

internal fun duration(long: Boolean) = if (long) ViewConfiguration.getLongPressTimeout() + 150L else 70L

internal fun gesture(hands: Hands, x: Int, y: Int, endX: Int, endY: Int, ms: Long, check: () -> Front) {
    if (Looper.myLooper() == Looper.getMainLooper() || hands.locked || ms !in 1..5000)
        throw Trouble(Line(PhoneText.GESTURE_UNAVAILABLE))
    val main = Handler(Looper.getMainLooper())
    val hidden = CountDownLatch(1)
    val done = CountDownLatch(1)
    var completed = false
    main.post {
        hands.conceal(true)
        main.postDelayed({ hidden.countDown() }, 60)
    }
    try {
        if (!hidden.await(500, TimeUnit.MILLISECONDS)) throw Trouble(Line(PhoneText.BUBBLE_BLOCKS))
        val path = Path().apply {
            moveTo(x.toFloat(), y.toFloat())
            if (x != endX || y != endY) lineTo(endX.toFloat(), endY.toFloat())
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, ms)).build()
        val area = Rect(minOf(x, endX), minOf(y, endY), maxOf(x, endX) + 1, maxOf(y, endY) + 1)
        val front = check()
        if (!front.bounds.contains(area) || front.above.any { Rect.intersects(area, Rect().also(it::getBoundsInScreen)) })
            throw Trouble(Line(PhoneText.SPOT_COVERED))
        val callback = object : AccessibilityService.GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription) { completed = true; done.countDown() }
            override fun onCancelled(gestureDescription: GestureDescription) { done.countDown() }
        }
        if (hands.locked) throw Trouble(Line(Line.Key.UNLOCK_FIRST))
        if (Thread.currentThread().isInterrupted) throw Halt()
        if (!hands.dispatchGesture(gesture, callback, main)) throw Trouble(Line(PhoneText.TOUCH_FAILED))
        if (!done.await(ms + 750, TimeUnit.MILLISECONDS) || !completed)
            throw Unsure(Line(PhoneText.TOUCH_UNSURE))
    } catch (_: InterruptedException) {
        throw Halt()
    } finally {
        main.post { hands.conceal(false) }
    }
}

private fun Front.alone() = window.type == Window.TYPE_APPLICATION && !keyboard &&
    all.none { it.id != key && (it.type == Window.TYPE_APPLICATION || it.type == Window.TYPE_ACCESSIBILITY_OVERLAY) }

internal suspend fun capture(hands: Hands, key: Int, check: () -> Front?): ByteArray? {
    // Earlier Android versions can picture the entire display only, including other apps.
    if (Build.VERSION.SDK_INT < 34) return null
    try {
        withContext(Dispatchers.Main.immediate) { hands.conceal(true) }
        delay(80)
        return withContext(Dispatchers.IO) {
            val front = check()?.takeIf { it.alone() } ?: return@withContext null
            val picture = withTimeoutOrNull(2200) {
                suspendCancellableCoroutine<Bitmap?> { result ->
                    hands.takeScreenshotOfWindow(key, hands.mainExecutor, object : AccessibilityService.TakeScreenshotCallback {
                        override fun onFailure(errorCode: Int) { result.resume(null) }
                        override fun onSuccess(screenshot: AccessibilityService.ScreenshotResult) {
                            screenshot.hardwareBuffer.use { buffer ->
                                if (result.isActive) result.resume(Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace))
                            }
                        }
                    })
                }
            } ?: return@withContext null
            try {
                val now = check() ?: return@withContext null
                if (!now.alone() || now.bounds != front.bounds || hands.locked) return@withContext null
                val bytes = ByteArrayOutputStream()
                if (!picture.compress(Bitmap.CompressFormat.PNG, 100, bytes)) null else bytes.toByteArray()
            } finally { picture.recycle() }
        }
    } catch (_: Trouble) { return null }
    catch (_: SecurityException) { return null }
    finally { withContext(NonCancellable + Dispatchers.Main.immediate) { hands.conceal(false) } }
}
