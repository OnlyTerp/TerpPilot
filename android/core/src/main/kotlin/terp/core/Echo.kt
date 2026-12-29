package terp.core

/** Compare only against this reply, in memory. Never execute a remainder cut from an echo. */
internal class Echo(reply: String) {
    private val text = Words.joined(reply.takeLast(12_000))
    private val words = text.split(' ').filter(String::isNotEmpty).toSet()
    fun matches(heard: String): Boolean {
        if (text.isBlank()) return false
        val said = Words.joined(heard)
        if (said.isBlank() || " $said " in " $text ") return true
        if (said.length >= 2 && said.any { it in '一'..'鿿' || it in 'ぁ'..'ヿ' || it in '가'..'힣' } && said in text) return true
        val items = said.split(' ')
        // Recognition may skip words, or prepend / append part of the user's speech.
        if (items.size > 1 && items.zipWithNext().any { (a, b) -> " $a $b " in " $text " }) return true
        return items.size >= 3 && items.count { it in words } * 3 >= items.size * 2
    }

    companion object {
        fun finished(words: String) = Words.joined(words) in setOf("stop listening", "that's all", "thats all",
            "that is all", "end conversation", "stop talking", "goodbye")
    }
}
