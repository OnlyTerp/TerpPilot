package com.onlyterp.terppilot

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import terp.core.View
import terp.core.View.Mode
import java.io.File
import java.io.IOException

/** One empty file while a request runs or an interruption is still unseen. Nothing of the request is in it. */
internal class Unfinished(private val file: File) {
    /** An earlier request was cut off, and nobody has seen that yet. */
    val cut = MutableStateFlow(false)
    private var working = false

    suspend fun follow(view: Flow<View>) {
        synchronized(this) { cut.value = file.exists() }
        view.map { it.mode == Mode.WORKING || it.mode == Mode.ASKING }.distinctUntilChanged().collect { works ->
            synchronized(this) {
                working = works
                if (works) try { file.createNewFile() } catch (_: IOException) {}
                else if (!cut.value) file.delete()
            }
        }
    }

    @Synchronized fun seen() { cut.value = false; if (!working) file.delete() }
}
