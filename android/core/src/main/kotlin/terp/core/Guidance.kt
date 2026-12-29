package terp.core

/** Only a direct request from the user can start guidance. A model's navigate step opens a preview. */
internal class Guidance private constructor(val step: Step?) {
    val destination = step?.string("to")
    private var route: Pair<String, String>? = null

    // Label cleanup belongs to one accessibility snapshot. Never reuse it for a later press.
    class View(private val page: Seen) {
        private val labels = page.rows.map { it.label.flat }
        val prompt = page.dialog != null || labels.any { it.equals("Welcome to Google Maps Navigation", true) }
        val usable = page.pack == maps && page.url.isBlank() && !prompt &&
            !page.partial && page.hidden == 0 && page.rows.none { it.secret || it.web }
        private fun button(i: Int, names: Set<String>) =
            page.rows[i].kind == Kind.BUTTON && labels[i].lowercase() in names

        val active = usable && page.rows.indices.any { page.rows[it].enabled && button(it, exitNames) }
        val places = if (!usable || active) emptyList() else page.rows.mapIndexedNotNull { i, row ->
            if (row.kind in placesKinds) (if (row.value.isBlank()) labels[i] else row.value.flat).lowercase() else null
        }
        val needsOrigin get() = places.any { it in missingOrigins }

        fun start(): Row? {
            if (!usable || active || page.rows.any { it.id == page.focus && it.kind.holdsText }) return null
            val index = page.rows.indices.singleOrNull { button(it, startNames) } ?: return null
            return page.rows[index].takeIf { it.enabled && !it.holds && it.url.isBlank() }
        }
    }

    fun active(page: Seen) = View(page).active
    fun target(page: Seen) = target(View(page))

    // An ordinary Start elsewhere on the map (e.g. a business card or a review) isn't the route button.
    fun target(view: View): Row? {
        val button = view.start() ?: return null
        val places = view.places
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
