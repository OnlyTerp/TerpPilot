package com.onlyterp.terppilot.hands

import org.junit.Assert.*
import org.junit.Test
import terp.core.Halt
import java.util.concurrent.CompletableFuture
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

class SiblingsTest {
    @Test fun `only the entire batch within budget can be used`() {
        val ready = CompletableFuture.completedFuture(1)
        assertTrue(awaitSiblings(arrayOf(ready)) { 500 })
        assertFalse(awaitSiblings(arrayOf(ready)) { 0 })
        val missing = CompletableFuture<Int>()
        var checks = 0
        assertFalse(awaitSiblings(arrayOf(ready, missing)) { if (++checks == 1) 1L else 0L })
        assertTrue(missing.isCancelled)
        assertFalse(missing.complete(2))
        val broken = CompletableFuture<Int>()
        broken.completeExceptionally(IllegalStateException())
        assertFalse(awaitSiblings(arrayOf(ready, broken)) { 500 })
    }

    @Test fun `disconnect abandons a stalled batch`() {
        val held = CompletableFuture<Int>()
        var connected = true
        assertThrows(Halt::class.java) {
            awaitSiblings(arrayOf(held)) {
                if (!connected) throw Halt()
                connected = false
                1L
            }
        }
        assertTrue(held.isCancelled)
    }

    @Test fun `an interrupted read leaves no usable late result`() {
        val held = CompletableFuture<Int>()
        val started = CountDownLatch(1)
        val stopped = CountDownLatch(1)
        val reader = thread(isDaemon = true) {
            try {
                awaitSiblings(arrayOf(held)) { started.countDown(); 30000L }
            } catch (_: Halt) {
                stopped.countDown()
            }
        }
        try {
            assertTrue(started.await(3, TimeUnit.SECONDS))
            reader.interrupt()
            assertTrue(stopped.await(3, TimeUnit.SECONDS))
            assertTrue(held.isCancelled)
        } finally {
            held.complete(1)
            reader.interrupt()
        }
    }
}
