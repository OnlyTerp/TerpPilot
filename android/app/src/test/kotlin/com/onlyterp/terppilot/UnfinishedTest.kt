package com.onlyterp.terppilot

import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import terp.core.View
import terp.core.View.Mode

class UnfinishedTest {
    @get:Rule val folder = TemporaryFolder()
    private val file by lazy { folder.root.resolve("unfinished") }

    /** One life of the app: it does [modes] and then ends without a word. */
    private fun life(vararg modes: Mode, seen: Boolean = false): Boolean = runBlocking {
        val view = MutableStateFlow(View())
        val unfinished = Unfinished(file)
        val follows = launch(Dispatchers.Unconfined) { unfinished.follow(view) }
        val cut = unfinished.cut.value
        if (seen) unfinished.seen()
        for (mode in modes) view.value = View(mode, "Text Priya")
        follows.cancelAndJoin()
        cut
    }

    @Test fun `a request that ended with the app is known until somebody has seen it`() {
        assertFalse(life(Mode.WORKING))
        assertTrue("nothing of it is written down", file.exists() && file.length() == 0L)
        assertTrue(life())
        assertTrue("Android started the app again, and nobody has looked yet", life(Mode.LISTENING, Mode.IDLE))
        assertTrue(life(seen = true))
        assertFalse(life())
    }

    @Test fun `a request that ended is not cut off`() {
        assertFalse(life(Mode.LISTENING, Mode.WORKING, Mode.ASKING, Mode.DONE))
        assertFalse(life(Mode.WORKING, Mode.ASKING))
        assertTrue("while a question waited", life(Mode.WORKING, Mode.DONE, Mode.IDLE))
        assertTrue("finishing the next request does not acknowledge the interruption", life(seen = true))
        assertFalse(life())
    }

    @Test fun `a widget starts work before Home opens`() = runBlocking {
        life(Mode.ASKING)
        val view = MutableStateFlow(View(Mode.WORKING))
        val unfinished = Unfinished(file)
        val follows = launch(Dispatchers.Unconfined) { unfinished.follow(view) }
        assertTrue(unfinished.cut.value)
        view.value = View(Mode.DONE)
        assertTrue(unfinished.cut.value)
        assertTrue(file.exists() && file.length() == 0L)
        view.value = View(Mode.WORKING)
        unfinished.seen()
        assertFalse(unfinished.cut.value)
        assertTrue("there is still work", file.exists())
        view.value = View(Mode.DONE)
        assertFalse(file.exists())
        follows.cancelAndJoin()
    }
}
