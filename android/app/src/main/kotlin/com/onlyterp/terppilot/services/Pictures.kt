package com.onlyterp.terppilot.services

import android.content.ContentValues
import android.content.Context
import android.hardware.camera2.CameraAccessException
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.provider.MediaStore
import com.onlyterp.terppilot.hands.Hands
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withTimeoutOrNull
import terp.core.Closed
import terp.core.Screen
import terp.core.Line
import terp.core.Trouble
import terp.core.Unsure
import java.io.IOException

// Android reports torch state through callbacks. Listen only for this request.
internal suspend fun Context.flashlight(on: Boolean, restoring: String? = null): (suspend () -> Unit)? {
    val cameras = getSystemService(CameraManager::class.java)
    try {
        val id = cameras.cameraIdList.firstOrNull {
            val lens = cameras.getCameraCharacteristics(it)
            lens[CameraCharacteristics.FLASH_INFO_AVAILABLE] == true &&
                lens[CameraCharacteristics.LENS_FACING] == CameraCharacteristics.LENS_FACING_BACK
        } ?: throw Trouble(Line(PhoneText.FLASH_MISSING))
        if (restoring != null && restoring != id) throw Trouble(Line(PhoneText.FLASH_CHANGED))
        val state = Channel<Boolean?>(Channel.CONFLATED)
        val callback = object : CameraManager.TorchCallback() {
            override fun onTorchModeChanged(cameraId: String, enabled: Boolean) {
                if (cameraId == id) state.trySend(enabled)
            }
            override fun onTorchModeUnavailable(cameraId: String) {
                if (cameraId == id) state.trySend(null)
            }
        }
        cameras.registerTorchCallback(mainExecutor, callback)
        try {
            val before = withTimeoutOrNull(1200) { state.receive() }
                ?: throw Trouble(Line(PhoneText.FLASH_BUSY))
            if (before == on) return null
            currentCoroutineContext().ensureActive()
            cameras.setTorchMode(id, on)
            if (withTimeoutOrNull(1200) { state.receive() } != on)
                throw Unsure(Line(PhoneText.FLASH_UNSURE))
            return { flashlight(before, id) }
        } finally {
            cameras.unregisterTorchCallback(callback)
            state.close()
        }
    } catch (_: CameraAccessException) {
        throw Trouble(Line(PhoneText.FLASH_BUSY))
    }
}

internal suspend fun Context.screenshot(screen: Screen?, closed: Closed): Line {
    if (screen == null) throw Trouble(Line(Line.Key.CANNOT_TAKE_PICTURE))
    fun checkScreen() {
        if (Hands.live?.locked != false || screen.closed != null || screen.partial || screen.rows.any { it.secret } ||
            closed.cover(screen.app, screen.pack, screen.title, screen.url, screen.isBrowser) != null)
            throw Trouble(Line(Line.Key.CANNOT_TAKE_PICTURE))
    }
    checkScreen()
    // Pilot hands us the one picture it already checked. Never fall back to a display capture.
    val bytes = screen.picture(keep = true)?.takeIf { it.isNotEmpty() } ?: throw Trouble(Line(Line.Key.CANNOT_TAKE_PICTURE))
    checkScreen()
    currentCoroutineContext().ensureActive()
    val png = bytes[0] == 0x89.toByte()
    val values = ContentValues().apply {
        val suffix = if (png) ".png" else ".jpg"
        put(MediaStore.MediaColumns.DISPLAY_NAME, "Screenshot_" + System.currentTimeMillis() + suffix)
        put(MediaStore.MediaColumns.MIME_TYPE, if (png) "image/png" else "image/jpeg")
        put(MediaStore.MediaColumns.RELATIVE_PATH, "Pictures/Screenshots")
        put(MediaStore.MediaColumns.IS_PENDING, 1)
    }
    val resolver = contentResolver
    val uri = resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
        ?: throw Trouble(Line(PhoneText.SCREENSHOT_FAILED))
    var saved = false
    try {
        resolver.openOutputStream(uri)?.use { it.write(bytes) } ?: throw IOException()
        // Compare in chunks so a large screen never needs a second full image buffer.
        resolver.openInputStream(uri)?.use { input ->
            val buffer = ByteArray(8192)
            var offset = 0
            while (offset < bytes.size) {
                currentCoroutineContext().ensureActive()
                val count = input.read(buffer, 0, minOf(buffer.size, bytes.size - offset))
                if (count <= 0) throw IOException()
                for (i in 0 until count) if (bytes[offset++] != buffer[i]) throw IOException()
            }
            if (input.read() != -1) throw IOException()
        } ?: throw IOException()
        checkScreen()
        currentCoroutineContext().ensureActive()
        values.clear()
        values.put(MediaStore.MediaColumns.IS_PENDING, 0)
        saved = resolver.update(uri, values, null, null) == 1
        if (!saved) throw IOException()
        return Line(PhoneText.SCREENSHOT_SAVED)
    } catch (_: IOException) {
        throw Trouble(Line(PhoneText.SCREENSHOT_SPACE))
    } finally {
        if (!saved) try { resolver.delete(uri, null, null) } catch (_: RuntimeException) { /* Pending rows expire. */ }
    }
}
