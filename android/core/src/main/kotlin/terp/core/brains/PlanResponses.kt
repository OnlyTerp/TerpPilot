package terp.core.brains

import kotlinx.serialization.json.*
import terp.core.Down
import terp.core.Line
import java.io.BufferedReader
import java.io.IOException

/** Plan requests must carry their context. There is no server-side conversation or previous response ID. */
internal fun planInput(model: String, rules: String, prior: List<JsonObject>, text: String) = buildJsonObject {
    put("model", model)
    put("store", false)
    put("stream", true)
    put("instructions", rules)
    putJsonArray("input") {
        addAll(prior)
        addJsonObject {
            put("role", "user")
            put("content", text)
        }
    }
}

internal fun planReply(input: BufferedReader, check: () -> Unit, emit: (String) -> Unit): String {
    val visible = Visible()
    val answer = StringBuilder()
    fun interrupted(): Nothing = throw Down(Line(Line.Key.BRAIN_INTERRUPTED))
    fun give(delta: String) {
        if (delta.isEmpty()) return
        check()
        emit(delta)
        answer.append(delta)
    }
    while (true) {
        check()
        val line = try { input.readLine() ?: interrupted() } catch (_: IOException) { interrupted() }
        if (!line.startsWith("data:")) continue
        val data = line.removePrefix("data:").trim()
        if (data == "[DONE]") interrupted()
        val item = try { Json.parseToJsonElement(data).jsonObject } catch (_: IllegalArgumentException) { interrupted() }
        when (item.field("type")) {
            "response.output_text.delta" -> give(visible.add(item.field("delta")))
            "response.refusal.delta", "response.refusal.done" -> throw Down(Line(Line.Key.BRAIN_REFUSED))
            "response.failed", "error" -> throw problem(0, data)
            "response.incomplete" -> throw Down(Line(Line.Key.BRAIN_STOPPED_EARLY))
            "response.completed" -> {
                val response = item["response"] as? JsonObject ?: interrupted()
                if (response.field("status") != "completed") interrupted()
                give(visible.end())
                if (!answer.hasAnswerText()) throw Down(Line(Line.Key.BRAIN_NO_ANSWER))
                return answer.toString()
            }
        }
    }
}
