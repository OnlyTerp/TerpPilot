package terp.core

/** Compare a single automatic reply against the complete question just read aloud. */
internal class Echo(question: String) {
    private val text = " ${Words.joined(question)} "

    fun matches(heard: String): Boolean {
        val phrase = Words.joined(heard)
        if (phrase.isBlank() || " $phrase " in text) return true
        // Only broaden the filter for possible approvals. Leave refusals and Stop alone.
        if (Trust.answer(heard) != true) return false
        if (phrase.any { it in '一'..'鿿' || it in 'ぁ'..'ヿ' || it in '가'..'힣' || it in 'ก'..'๛' } &&
            phrase.replace(" ", "") in text.replace(" ", "")) return true
        // Recognition can miss words or combine part of the reading with the user's speech.
        val words = phrase.split(' ')
        return words.size >= 2 && words.count { " $it " in text } * 3 >= words.size * 2
    }
}
