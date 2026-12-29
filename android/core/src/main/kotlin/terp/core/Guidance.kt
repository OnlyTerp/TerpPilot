package terp.core

/** Only a direct request from the user can start guidance. A model's navigate step opens a preview. */
internal class Guidance private constructor(val step: Step?) {
    val destination = step?.string("to")
    private var route: Pair<String, String>? = null

    private fun labels(page: Seen) = page.rows.filter { it.kind in placesKinds }.map { (it.value.ifBlank { it.label }).flat.lowercase() }

    fun needsOrigin(page: Seen) = usable(page) && labels(page).any { it in missingOrigins }

    // On a fresh install the welcome notice may be an ordinary page, not a dialog.
    fun prompt(page: Seen) = page.dialog != null || page.rows.any {
        it.label.flat.equals("Welcome to Google Maps Navigation", true)
    }

    fun usable(page: Seen) = page.pack == maps && page.url.isBlank() && !prompt(page) &&
        !page.partial && page.hidden == 0 && page.rows.none { it.secret || it.web }

    fun active(page: Seen) = usable(page) && page.rows.any { it.enabled && it.kind == Kind.BUTTON &&
        it.label.flat.lowercase() in exitNames }

    // An ordinary Start elsewhere on the map (e.g. a business card or a review) isn't the route button.
    fun target(page: Seen): Row? {
        if (!usable(page) || active(page) || page.rows.any { it.id == page.focus && it.kind.holdsText }) return null
        val button = page.rows.singleOrNull { it.kind == Kind.BUTTON && it.label.flat.lowercase() in startNames }
            ?.takeIf { it.enabled && !it.holds && it.url.isBlank() } ?: return null
        val places = labels(page)
        val origin = places.singleOrNull { it in origins } ?: return null
        val to = destination?.flat?.lowercase()
        // Maps exposes both text and a content description on the same row, e.g. "Paris, Destination, Paris".
        val place = places.mapNotNull { name ->
            when {
                name.startsWith("destination, ") -> name.removePrefix("destination, ")
                name.startsWith("destination: ") -> name.removePrefix("destination: ")
                ", destination, " in name -> name.substringBefore(", destination, ").takeIf { it == name.substringAfter(", destination, ") }
                else -> null
            }
        }
        val actual = if (place.isNotEmpty()) place.singleOrNull() ?: return null else {
            // Some versions have no description. Only an exact requested name can stand in for it.
            to?.takeIf { wanted -> places.count { it == wanted } == 1 } ?: return null
        }
        if (actual.isBlank() || to != null && actual != to) return null
        val labels = origin to actual
        if (route == null) route = labels
        return button.takeIf { route == labels }
    }

    companion object {
        const val maps = "com.google.android.apps.maps"
        private val origins = setOf("your location", "current location", "start location, your location",
            "your location, start location, your location", "your location, start location")
        private val missingOrigins = setOf("choose start location", "choose starting point", "choose starting location")
        private val startNames = setOf("start", "start navigation", "start driving", "start navigating")
        private val exitNames = setOf("exit navigation", "stop navigation", "end navigation", "stop guidance")
        private val placesKinds = setOf(Kind.FIELD, Kind.TEXT, Kind.BUTTON, Kind.ROW)
        private val prefix = Regex("""(?i)^(?:(?:please|would you|could you|can you|i want you to|i need you to)[ ,]+)*(?:(?:use|open|launch) (?:google )?maps(?: to|,? and(?: then)?) )?""")
        private val here = Regex("""(?i)(?:start (?:navigating|navigation|guidance)|start (?:the |this )?route|navigate there)(?: (?:in|on) (?:google )?maps)?[.!]?""")
        private val command = Regex("""(?i)(navigate(?: me)?|start navigation|start navigating|take me|drive(?: me)?|walk|bike|cycle) to (.+)""")
        private val startAfter = Regex("""(?i)(?:,? (?:and |then |and then ))(?:press start|start (?:navigation|navigating|guidance))[.!]?$""")
        private val directions = Regex("""(?i)(?:get |show (?:me )?)?directions to (.+)""")

        fun read(goal: String): Guidance? {
            if (goal.length > 320 || goal.any { it == '\n' || it == '?' }) return null
            val words = prefix.replaceFirst(goal.flat, "").replace(Regex("""(?i),? please[.!]?$"""), "")
            if (Regex("""(?i)\b(?:but|except|without|don['’]?t|do not|never|cancel|instead|just show)\b""").containsMatchIn(words)) return null
            if (words.startsWith("take me to ", true) && prefix.find(goal.flat)?.value?.contains("maps", true) != true) return null
            if (here.matches(words)) return Guidance(null)
            val head = startAfter.replace(words, "")
            if (Reflexes.hasJoin(head)) return null
            val match = command.matchEntire(head) ?: directions.matchEntire(head)?.takeIf { head != words }
            val literal = when {
                match == null -> head.takeIf { it.matches(Regex("(?i)(?:navigate(?: to)?|drive(?: me)?|walk|bike|cycle) home[.!]?")) } ?: return null
                else -> {
                    val mode = when (match.groupValues[1].lowercase()) {
                        "walk", "bike", "cycle" -> match.groupValues[1]
                        else -> "navigate"
                    }
                    "$mode to ${match.groupValues.last()}"
                }
            }
            // Let the existing shortcut reject qualifiers, unresolved references and ambiguous places.
            val action = (Reflexes.read(literal, null, emptyList()) as? Move.Do)?.steps?.singleOrNull()
            return action?.takeIf { it.act == "navigate" }?.let(::Guidance)
        }
    }
}
