package terp.core

/** The text being edited and the one place where a speech result may go. Keep it in memory only: it can hold private words. */
class SpeechDraft(text: String = "", start: Int = 0, end: Int = start) {
    var text = text
        private set
    var start = minOf(start, end)
        private set
    var end = maxOf(start, end)
        private set
    var pending = false
        private set

    /** Remembers what the next result may replace. The selection can run backwards. */
    fun begin(text: String, start: Int, end: Int) {
        this.text = text
        this.start = minOf(start, end)
        this.end = maxOf(start, end)
        pending = true
    }

    /** Uses up the pending request. Returns the edited text with the cursor at [start], or null if nothing may change. */
    fun finish(currentText: String, words: String?): String? {
        if (!pending) return null
        pending = false
        if (words.isNullOrBlank() || currentText != text || start < 0 || end > text.length) return null
        text = text.replaceRange(start, end, words)
        start += words.length
        end = start
        return text
    }
}
