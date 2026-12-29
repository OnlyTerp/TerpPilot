package com.onlyterp.terppilot.draw

import android.graphics.Bitmap
import kotlinx.serialization.json.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Draws what the file in the property "draw.jobs" lists, one picture to a line. lab/draw.py writes that file. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class Draw {
    @Test fun draw() {
        val jobs = File(System.getProperty("draw.jobs") ?: return)
        val out = File(System.getProperty("draw.out")!!)
        val report = File(jobs.path + ".result")
        report.delete()
        for (line in jobs.readLines().filter { it.isNotBlank() }) {
            val job = Json.parseToJsonElement(line).jsonObject
            fun word(name: String) = job.getValue(name).jsonPrimitive.content
            val file = word("file")
            val start = System.nanoTime()
            val answer = try {
                val look = Look(word("width").toInt(), word("height").toInt(), word("dpi").toInt(), word("text").toFloat(),
                    word("language"), word("dark").toBoolean(), word("bold").toBoolean())
                val drawing = Stage.draw(scenes.single { it.name == word("scene") }, look)
                drawing.first.save(File(out, "$file.png"))
                drawing.whole?.save(File(out, "${file}_full.png"))
                buildJsonObject {
                    put("file", file)
                    put("full", drawing.whole != null)
                    putJsonArray("faults") { drawing.faults.forEach { addJsonArray { add(it.kind); add(it.what); add(it.more) } } }
                }
            } catch (why: Throwable) {
                buildJsonObject { put("file", file); put("error", why.stackTraceToString().take(1500)) }
            }
            report.appendText(JsonObject(answer + ("ms" to JsonPrimitive((System.nanoTime() - start) / 1_000_000))).toString() + "\n")
        }
    }

    private fun Bitmap.save(to: File) {
        to.outputStream().use { compress(Bitmap.CompressFormat.PNG, 100, it) }
        recycle()
    }
}
