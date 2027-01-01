package terp.core

import kotlin.math.roundToInt
import kotlinx.serialization.json.*

/**
 * What the user said about their electric car, for a trip that may need a charging stop.
 * Only their own words and saved notes count, never the screen. In doubt a detail is missing, so the brain asks.
 */
internal data class EvTrip(
    /** With a full battery, in km. */
    val range: Int? = null,
    val charge: Int? = null,
    val reserve: Int? = null,
    val target: Int? = null,
    val port: Port? = null,
) {
    enum class Port(val title: String, pattern: String) {
        // The longer names come first: "CCS Type 2" is no Type 2 socket.
        CCS1("CCS1", "ccs[ -]?(?:combo|type)?[ -]?(?:1|one)|type[ -]?1 ccs|combo[ -]?1"),
        CCS2("CCS2", "ccs[ -]?(?:combo|type)?[ -]?(?:2|two)|type[ -]?2 ccs|combo[ -]?2"),
        TYPE1("Type 1 (J1772)", "type[ -]?(?:1|one)|(?:sae )?j[ -]?1772"),
        TYPE2("Type 2", "type[ -]?(?:2|two)"),
        CHADEMO("CHAdeMO", "chademo"),
        NACS("NACS", "nacs");

        // "CCS 1 or 2" names no port, and a note about diabetes is not about a car.
        internal val said = Regex("""(?<![\p{L}\p{N}])(?:$pattern)(?![\p{L}\p{N}]| diabet| ?(?:or|and|/) ?[12]\b)""")
    }

    /** What a charging stop cannot be planned without. */
    fun missing(): List<String> = listOfNotNull(
        "range".takeIf { range == null },
        "charge now".takeIf { charge == null },
        "port".takeIf { port == null },
    )

    private fun given(): List<String> = listOfNotNull(
        range?.let { "full range $it km" },
        charge?.let { "charge now $it%" },
        reserve?.let { "reserve $it%" },
        target?.let { "charge to $it%" },
        port?.let { "port ${it.title}" },
    )

    companion object {
        /** [texts]: what the user said and had saved. A line of talk begins with who said it, and only "user:" counts. */
        fun read(texts: List<String>): EvTrip {
            val found = Found()
            for (text in texts) {
                val said = text.flat.lowercase().replace('’', '\'')
                if (!said.startsWith("assistant:")) found.add(said.removePrefix("user:").replace(':', ' ').flat)
            }
            // Two different values are no value.
            return EvTrip(found.range.singleOrNull(), found.charge.singleOrNull(), found.reserve.singleOrNull(),
                found.target.singleOrNull(), found.port.singleOrNull())
        }

        /** For the brain, or "" if [goal] is no trip with an electric car. It informs and blocks nothing. */
        fun prompt(goal: String, later: List<String>, recent: List<String>, facts: String): String {
            if (!about(goal)) return ""
            val trip = read(listOf(goal) + later + recent.filter { it.startsWith("user:") } + notes(facts))
            val given = trip.given()
            val missing = trip.missing()
            return (if (given.isEmpty()) "" else "\nEV details given " + given.joinToString()) +
                if (missing.isEmpty()) "" else "\nStill needed " + missing.joinToString() + ", ask before planning a charging stop"
        }

        /** The facts hold the clock, the volume and more. Only the line with the saved notes is in the user's words. */
        private fun notes(facts: String): List<String> = facts.lines().filter { it.startsWith("Notes:") }.flatMap { line ->
            runCatching { Json.parseToJsonElement("[" + line.removePrefix("Notes:") + "]").jsonArray.map { it.jsonPrimitive.content } }
                .getOrDefault(emptyList())
        }

        private fun about(goal: String): Boolean {
            val said = toCharger.replace(goal.flat.lowercase().replace('’', '\''), " ")
            return trip.containsMatchIn(said) && (car.containsMatchIn(said) || charging.containsMatchIn(device.replace(said, " ")))
        }

        private val car = Regex("""\b(?:b?evs?|electric (?:car|vehicle|suv|van|ute|truck)s?|(?:my|our) (?:tesla|polestar|ioniq))\b""")
        private val charging = Regex("""\b(?:re)?charging\b|\bchargers?\b|\bcharge (?:stop|point|up)s?\b|""" +
            """\b(?:to|and|then) (?:re)?charge\b(?! (?:me|him|her|them|it to|(?:my |the |a )?(?:card|account|fee)))""")
        private val trip = Regex("""\b(?:trip|route|journey|navigate|directions|(?<!google )drive|driving|travel(?:ling|ing)?|on the way|(?:go|going|get|take me|way|head|heading) to)\b""")
        private const val DEVICES = "phone|tablet|watch|laptop|earbuds|headphones|power ?bank|camera"
        private val device = Regex("""\bcharg(?:e|ing) (?:(?:my|the|your|a) )?(?:$DEVICES)\b|\b(?:$DEVICES) charg(?:ers?|ing)\b""")
        /** The charger is where they want to go, not a stop on the way. */
        private val toCharger = Regex("""\bto (?:(?:the|an?|my|nearest|closest|next|ev|tesla|car|fast|free|public|electric|vehicle) )*""" +
            """(?:chargers?|charging (?:station|point)s?)(?: (?:near|close to) (?:me|here)| nearby)?\W*$""")

        private const val ROUGHLY = "about|around|roughly|approximately|only|just"
        private val amount = Regex("""(?<![\d.,-])((?:\d{1,3}(?:,\d{3})+|\d{1,4})(?:\.\d+)?)[ -]?""" +
            """(?:(%|percent|per cent)|(kilomet(?:er|re)s?|kms?)|(miles?|mi))(?![\p{L}\p{N}/]| (?:per|an) hour)""")
        private val cut = Regex("""[,;!?()]|\.(?!\d)| [-–—] |\b(?:and|but|then|so)\b""")
        private val subject = Regex("""\b(?:i'?m|i am|we're|we are|it'?s|it is|i have|i've|i want|i need|my|currently)\b""")
        private val negated = Regex("""(?:\b(?:not|no|without|never)|n't(?: (?:have|use|take))?)(?: (?:an?|the))? $""")

        private val rangeBefore = Regex("""\brange(?: (?:of|for|on|my|our|the|ev|car|is|up to|$ROUGHLY))*$|""" +
            """\b(?:does|gets|(?:i|we) get|(?:it|car|ev) (?:goes|drives|(?:can|will) (?:do|go|get|drive|travel))|full charge(?: is| gives)?)(?: (?:up to|a full|$ROUGHLY))*$""")
        private val rangeAfter = Regex("""^(?:of )?(?:(?:full|total|max|maximum|real|ev) )*range\b|""" +
            """^(?:on|per|from) (?:(?:a|one|full|single) )*charge\b|^(?:when )?full(?:y charged)?\b""")
        /** How far it still goes, or how far away something is. */
        private val notFull = Regex("""\b(?:remaining|left|away|now|currently|current)\b""")

        private val other = Regex("""\b(?:$DEVICES|volume|brightness|screen|flashlight|humidity|discount)\b""")
        private val reserveBefore = Regex("""\b(?:arriv(?:e|es|ing|al)|reserve|buffer|spare|minimum|get there|end up|keep(?! charging))\b|""" +
            """\bleave (?:me )?(?:(?:at least|$ROUGHLY) ?)*$|(?:\b(?:not|never)|n't)(?: \p{L}+){0,3} (?:below|under)$""")
        private val reserveAfter = Regex("""\b(?:reserve|buffer|spare|on arrival|when (?:i|we) (?:arrive|get there)|at the (?:end|destination))\b""")
        private val targetBefore = Regex("""\b(?:re)?charg(?:e|ing)\b(?: \p{L}+){0,4}? (?:up to|to|until|till)(?: (?:$ROUGHLY))*$|""" +
            """\b(?:target|charg(?:e|ing) limit|stop charging)(?: (?:of|is|at|$ROUGHLY))*$""")
        private val targetAfter = Regex("""^(?:charg(?:e|ing) )?(?:target|limit)\b""")
        private val chargeBefore = Regex("""(?:^at|\b(?:i'?m|i am|we're|we are|it'?s|it is|car|ev|vehicle|battery|charge|soc|now|currently|have|got|start|starting|leave|leaving))""" +
            """(?: (?:is|now|currently|level|sitting|at|with|charged to|$ROUGHLY))*$""")
        private val chargeAfter = Regex("""^(?:charged?|battery|full|left|soc|now)\b""")
        private val wished = Regex("""\b(?:want|need|get|set|charge) (?:it|(?:the|my) (?:car|ev|battery))\b|\b(?:until|till|limit|below|under|above|over)\b""")
    }

    private class Found {
        val range = mutableSetOf<Int>()
        val charge = mutableSetOf<Int>()
        val reserve = mutableSetOf<Int>()
        val target = mutableSetOf<Int>()
        val port = mutableSetOf<Port>()

        fun add(text: String) {
            var said = text
            var named = false
            for (one in Port.entries) {
                val line = said
                said = one.said.replace(line) {
                    if (!negated.containsMatchIn(line.substring(0, it.range.first))) {
                        port += one
                        named = true
                    }
                    " , "
                }
            }
            val amounts = amount.findAll(said).toList()
            // "400 km, 80%, CCS2" answers the question without another word.
            val bare = named && amount.replace(said, " ").none(Char::isLetter)
            amounts.forEachIndexed { i, it ->
                val percent = it.groups[2] != null
                val next = amounts.getOrNull(i + 1)
                val before = before(said.substring(amounts.getOrNull(i - 1)?.range?.last?.plus(1) ?: 0, it.range.first), i == 0)
                val gap = said.substring(it.range.last + 1, next?.range?.first ?: said.length)
                val after = after(gap, next == null || (next.groups[2] != null) != percent)
                val number = it.groupValues[1].replace(",", "").toDouble()
                if (percent) percent(number, before, after, bare)
                else distance(if (it.groups[4] != null) number * 1.609344 else number, before, after, bare,
                    // "400 km at 80%" can be what is left now.
                    partly = next != null && !cut.containsMatchIn(gap) && !subject.containsMatchIn(gap) && gap.trimEnd().endsWith(" at"))
            }
        }

        /** The words in front of an amount that belong to it. Speech often comes without commas. */
        private fun before(gap: String, first: Boolean): String {
            val end = gap.split(cut).last()
            val own = if (first || end.length < gap.length) null else subject.findAll(end).lastOrNull()
            return end.substring(own?.range?.first ?: 0).flat
        }

        /** The words behind it. Without a break, they may belong to the next amount unless that is of [another] kind. */
        private fun after(gap: String, another: Boolean): String {
            val start = gap.split(cut).first()
            val own = subject.find(start)
            return when {
                start.length < gap.length -> start
                own != null -> start.substring(0, own.range.first)
                another -> start
                else -> ""
            }.flat
        }

        private fun distance(km: Double, before: String, after: String, bare: Boolean, partly: Boolean) {
            if (km !in 10.0..2000.0 || partly || notFull.containsMatchIn(before) || notFull.containsMatchIn(after)) return
            if (bare || rangeBefore.containsMatchIn(before) || rangeAfter.containsMatchIn(after)) range += km.roundToInt()
        }

        private fun percent(number: Double, before: String, after: String, bare: Boolean) {
            if (number > 100 || other.containsMatchIn(before) || other.containsMatchIn(after)) return
            val kind = when {
                reserveBefore.containsMatchIn(before) || reserveAfter.containsMatchIn(after) -> reserve
                targetBefore.containsMatchIn(before) || targetAfter.containsMatchIn(after) -> target
                wished.containsMatchIn(before) -> return
                bare || chargeBefore.containsMatchIn(before) || chargeAfter.containsMatchIn(after) -> charge
                else -> return
            }
            kind += number.roundToInt()
        }
    }
}
