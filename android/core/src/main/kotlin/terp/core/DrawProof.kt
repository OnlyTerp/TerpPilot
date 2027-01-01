package terp.core

import kotlin.math.abs
import kotlin.math.sqrt
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

/** Compare the same display pixels before and after drawing, counting only those near the pen. */
internal object DrawProof {
    private const val PAD = 12

    private class Segment(val stroke: Int, val offset: Double, val a: Pair<Int, Int>, b: Pair<Int, Int>) {
        val dx = b.first.toDouble() - a.first
        val dy = b.second.toDouble() - a.second
        val squared = dx * dx + dy * dy
        val length = sqrt(squared)

        /** Closest projection distance along this stroke if `(x, y)` is within 10 px of the segment, else null. */
        fun distanceIfNear(x: Int, y: Int): Double? {
            val u = x.toDouble() - a.first
            val v = y.toDouble() - a.second
            val t = if (squared == 0.0) 0.0 else ((u * dx + v * dy) / squared).coerceIn(0.0, 1.0)
            val ex = u - t * dx
            val ey = v - t * dy
            return if (ex * ex + ey * ey <= 100.0) offset + t * length else null
        }

        // Split long diagonals so a crop never spans the empty corners of a large screen.
        fun chunks(page: Seen): Sequence<Box> = sequence {
            val count = 1 + (maxOf(abs(dx), abs(dy)) / 256).toInt()
            fun point(i: Int) = (a.first + dx * i / count).toInt() to (a.second + dy * i / count).toInt()
            // Even an implausibly large display gets only a bounded, evenly spaced sample.
            val samples = minOf(count, 32)
            for (i in 0 until samples) {
                val part = (i.toLong() * count / samples).toInt()
                val (x, y) = point(part)
                val (endX, endY) = point(part + 1)
                yield(Box(minOf(x, endX), minOf(y, endY), maxOf(x, endX) + 1, maxOf(y, endY) + 1).padded(page))
            }
        }
    }

    private fun Box.padded(page: Seen) = Box(
        (left - PAD).coerceAtLeast(0), (top - PAD).coerceAtLeast(0),
        minOf(right.toLong() + PAD, page.width.toLong()).toInt(),
        minOf(bottom.toLong() + PAD, page.height.toLong()).toInt()
    )

    private fun different(a: Int, b: Int): Boolean {
        fun delta(shift: Int) = abs(((a ushr shift) and 255) - ((b ushr shift) and 255))
        return maxOf(delta(16), delta(8), delta(0)) >= 24
    }

    suspend fun changed(screen: Screen, page: Seen, paths: List<List<Pair<Int, Int>>>, before: ByteArray, after: ByteArray): Boolean {
        val points = paths.flatten()
        if (points.isEmpty() || points.any { (x, y) -> x !in 0 until page.width || y !in 0 until page.height }) return false
        val bounds = Box(points.minOf { it.first }, points.minOf { it.second },
            points.maxOf { it.first } + 1, points.maxOf { it.second } + 1).padded(page)
        val strokeLengths = DoubleArray(paths.size)
        val segments = buildList {
            for ((stroke, path) in paths.withIndex()) {
                if (path.isEmpty()) continue
                var along = 0.0
                if (path.size == 1) {
                    add(Segment(stroke, 0.0, path[0], path[0]))
                } else {
                    for (pair in path.zipWithNext()) {
                        val seg = Segment(stroke, along, pair.first, pair.second)
                        add(seg)
                        along += seg.length
                    }
                }
                strokeLengths[stroke] = along
            }
        }
        val length = strokeLengths.sum()
        val needed = (length * 0.15).toInt().coerceIn(8, 48)
        // Remember distinct changed display pixels, even where strokes or crops overlap.
        val changed = mutableSetOf<Long>()
        val strokeHits = BooleanArray(paths.size)
        val strokeBins = IntArray(paths.size)
        fun strokeSatisfied(stroke: Int): Boolean {
            if (paths[stroke].isEmpty()) return true
            return if (strokeLengths[stroke] >= 60.0) Integer.bitCount(strokeBins[stroke]) >= 2
            else strokeHits[stroke]
        }
        var strokesSatisfied = (paths.indices).count(::strokeSatisfied)
        // Fail closed if a plan retraces long strokes without producing enough visible ink.
        var cropsLeft = 64
        var pixelsLeft = 4_000_000L
        fun read(box: Box): Pair<IntArray, IntArray>? {
            if (box.area == 0L || cropsLeft-- <= 0) return null
            fun crop(image: ByteArray) = screen.pixels(image, box)?.takeIf {
                it.width == box.width && it.height == box.height && it.argb.size.toLong() == box.area
            }?.argb
            val old = crop(before)?.copyOf() ?: return null
            val new = crop(after) ?: return null
            return old to new
        }
        // Decode a small drawing just once per image. For a large one, keep only one chunk at a time.
        val shared = if (bounds.area <= 512_000L) read(bounds) ?: return false else null
        for (segment in segments) for (chunk in segment.chunks(page)) {
            currentCoroutineContext().ensureActive()
            pixelsLeft -= chunk.area
            if (pixelsLeft < 0) return false
            val crop = if (shared == null) chunk else bounds
            val (old, new) = shared ?: read(chunk) ?: return false
            val stroke = segment.stroke
            val strokeLen = strokeLengths[stroke]
            var satisfied = strokeSatisfied(stroke)
            for (y in chunk.top until chunk.bottom) for (x in chunk.left until chunk.right) {
                val along = segment.distanceIfNear(x, y) ?: continue
                val index = (y - crop.top) * crop.width + (x - crop.left)
                if (different(old[index], new[index])) {
                    changed.add(y.toLong() * page.width + x)
                    strokeHits[stroke] = true
                    if (strokeLen >= 60.0) {
                        val bin = (along / strokeLen * 3.0).toInt().coerceIn(0, 2)
                        strokeBins[stroke] = strokeBins[stroke] or (1 shl bin)
                    }
                    if (!satisfied && strokeSatisfied(stroke)) {
                        satisfied = true
                        strokesSatisfied++
                    }
                    if (changed.size >= needed && strokesSatisfied == paths.size) return true
                }
            }
        }
        return false
    }
}
