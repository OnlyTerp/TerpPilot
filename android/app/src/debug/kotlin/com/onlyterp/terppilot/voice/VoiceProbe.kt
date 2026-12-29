package com.onlyterp.terppilot.voice

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.graphics.PixelFormat
import android.util.Log
import android.view.Gravity
import android.view.WindowManager
import android.widget.Button
import com.onlyterp.terppilot.hands.Hands
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Exercise the foreground service from an actual overlay tap. Never create a speech engine or recorder. */
class VoiceProbe : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (android.os.Build.HARDWARE !in setOf("ranchu", "goldfish")) return
        val hands = Hands.live ?: return
        val windows = hands.getSystemService(WindowManager::class.java)
        val button = Button(hands).apply { setText(android.R.string.ok) }
        val params = WindowManager.LayoutParams(240, 160, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT)
        params.gravity = Gravity.CENTER
        windows.addView(button, params)
        button.postDelayed({ if (button.isAttachedToWindow) windows.removeView(button) }, 30_000)
        button.setOnClickListener {
            windows.removeView(button)
            CoroutineScope(Dispatchers.Main).launch {
                var levels = 0
                var partials = 0
                try {
                    val result = Listening.during(hands) {
                        Log.i("VoiceProbe", "ready")
                        pretend(Sentence({ partials++ }, { levels++ }))
                    }
                    check(result == "Open Maps" && partials == 1 && levels == 2)
                    Log.i("VoiceProbe", "passed partials=$partials levels=$levels")
                } catch (_: Exception) {
                    Log.i("VoiceProbe", "failed")
                }
            }
        }
    }
}

internal suspend fun pretend(sentence: Sentence): String = coroutineScope {
    launch {
        sentence.loud(6f)
        sentence.partial("Open")
        delay(3000)
        sentence.end()
        sentence.heard("Open Maps")
    }
    sentence.await(CompletableDeferred()) { error("Unexpected second tap") }
}
