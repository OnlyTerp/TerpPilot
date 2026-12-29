package terp.core.brains

import kotlinx.serialization.json.*
import terp.core.Down
import terp.core.Line
import terp.core.Settings
import java.io.BufferedReader
import java.io.IOException

/** Plan requests must carry their context. There is no server-side conversation or previous response ID. */
internal fun planInput(model: String, rules: String, prior: List<JsonObject>, text: String,
    effort: String = "", fast: Boolean = false) = buildJsonObject {
    put("model", model)
    put("store", false)
    put("stream", true)
    put("instructions", rules)
    if (effort in Settings.planEfforts) putJsonObject("reasoning") { put("effort", effort) }
    if (fast) put("service_tier", "priority")
    putJsonArray("input") {
        addAll(prior)
        addJsonObject {
            put("role", "user")
            put("content", text)
        }
    }
}

/** What the server says went wrong. A failed response repeats the whole request, and its words must not be taken for the reason. */
internal class PlanError(val code: String, val detail: String)

internal fun planError(text: String): PlanError {
    var item = try { Json.parseToJsonElement(text) as? JsonObject } catch (_: IllegalArgumentException) { null }
        ?: return PlanError("", text)
    repeat(4) { item = listOf("response", "error", "detail").firstNotNullOfOrNull { item[it] as? JsonObject } ?: item }
    // Signing in has the code in "error", the API in "error.code".
    val code = item.field("error").ifEmpty { item.field("code") }
    return PlanError(code, listOf(code, item.field("type"), item.field("message"), item.field("detail")).joinToString(" ").trim())
}

/** There is no key to check here. Each of these has its own way out. */
internal fun planProblem(status: Int, text: String): Down {
    val why = planError(text)
    return when {
        why.code == "subscription_sharing_usage_limit_exceeded" -> Down(Line(Line.Key.BRAIN_PLAN_LIMIT))
        why.code == "subscription_sharing_unsupported_capability" -> Down(Line(Line.Key.BRAIN_CANNOT_HANDLE))
        why.code == "subscription_sharing_usage_unavailable" || why.code == "subscription_sharing_user_unavailable" ->
            Down(Line(Line.Key.BRAIN_BUSY))
        status == 401 || why.code in listOf("subscription_sharing_invalid_user", "invalid_token", "invalid_api_key") ->
            Down(Line(Line.Key.BRAIN_PLAN_SIGN_IN))
        status == 403 || why.code.startsWith("subscription_sharing_") || why.code.startsWith("chatpass_") ->
            Down(Line(Line.Key.BRAIN_PLAN_NOT_ALLOWED))
        else -> problem(status, why.detail)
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
        if (data.isEmpty()) continue
        if (data == "[DONE]") interrupted()
        val item = try { Json.parseToJsonElement(data).jsonObject } catch (_: IllegalArgumentException) { interrupted() }
        when (item.field("type")) {
            "response.output_text.delta" -> give(visible.add(item.field("delta")))
            "response.refusal.delta", "response.refusal.done" -> throw Down(Line(Line.Key.BRAIN_REFUSED))
            "response.failed", "error" -> throw planProblem(0, data)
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
