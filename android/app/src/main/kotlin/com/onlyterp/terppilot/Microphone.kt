package com.onlyterp.terppilot

import android.Manifest
import android.app.AppOpsManager
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioManager
import android.os.Process
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** Whether TerpPilot can hear anything at all. The pages, the bubble, the widgets, the tile and the menu of the launcher all ask here, so that none of them offers "Talk" for nothing. */
internal object Microphone {
    private val turns = MutableStateFlow(0)
    /** It counts on whenever Android changed something about the microphone, also while a page of the app is open. */
    val changed: StateFlow<Int> get() = turns

    fun visible(context: Context): Boolean {
        val manager = context.getSystemService(android.app.NotificationManager::class.java) ?: return false
        return manager.areNotificationsEnabled() &&
            manager.getNotificationChannel(Notices.MICROPHONE)?.importance != android.app.NotificationManager.IMPORTANCE_NONE
    }

    fun allowed(context: Context) = context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    /**
     * Android's own switch closes the microphone to every app, and the permission stays as it was. AudioManager does not tell an app of that switch.
     * What Android has noted for this app does: "ignored" while the switch is off. The raw note is the same whether the app is in front or not.
     */
    fun shut(context: Context) = allowed(context) && (context.getSystemService(AudioManager::class.java)?.isMicrophoneMute == true || noted(context) == AppOpsManager.MODE_IGNORED)

    fun open(context: Context) = allowed(context) && !shut(context)

    private fun noted(context: Context) = try {
        context.getSystemService(AppOpsManager::class.java)?.unsafeCheckOpRawNoThrow(AppOpsManager.OPSTR_RECORD_AUDIO, Process.myUid(), context.packageName)
    } catch (_: RuntimeException) { null }

    fun watch(context: Context) {
        try { context.getSystemService(AppOpsManager::class.java)?.startWatchingMode(AppOpsManager.OPSTR_RECORD_AUDIO, null) { _, _ -> turns.value++ } } catch (_: RuntimeException) { /* Then it is looked at when a page opens. */ }
    }
}
