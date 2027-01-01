package terp.core

/** What the debug preview remembers about its own volume changes. It never touches the phone. */
class PreviewVolume {
    private data class Change(val before: Int, val after: Int, val max: Int)

    private var undo: Change? = null

    /** The level before the last verified mute. Spending or losing the undo does not clear it. */
    var unmuteTarget: Int? = null
        private set

    /** A new attempt must never leave an older change to undo, even if it moves nothing. */
    fun beginChange() { undo = null }

    /** Call with the level read back from Android. Only a change that landed as asked can be undone. */
    fun verified(before: Int, requested: Int, actual: Int, max: Int) {
        undo = null
        if (actual != requested || actual == before) return
        undo = Change(before, actual, max)
        unmuteTarget = before.takeIf { actual == 0 }
    }

    /** The level to go back to, once. A volume that has moved since then spends the undo too. */
    fun takeUndo(current: Int, max: Int): Int? {
        val change = undo
        undo = null
        return change?.takeIf { it.after == current && it.max == max }?.before
    }
}
