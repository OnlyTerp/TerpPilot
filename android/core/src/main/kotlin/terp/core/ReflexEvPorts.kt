package terp.core

internal object ReflexEvPorts {
    private val names = mapOf(
        "type 2" to "Type 2", "type2" to "Type 2",
        "ccs2" to "CCS2", "ccs 2" to "CCS2",
        "j1772" to "J1772", "j 1772" to "J1772",
        "ccs1" to "CCS1", "ccs 1" to "CCS1",
        "chademo" to "CHAdeMO", "nacs" to "NACS"
    )
    private val type = names.keys.joinToString("|", "(", ")")
    private val plug = "(?:a |an )?$type (?:plug |connector |charger )?"
    private val inlet = "(?:a |an |my )?$type (?:port|inlet|car)[?.]?"
    private val fits = Regex("(?:does|will|can) $plug(?:fit|work with|charge) $inlet")
    private val use = Regex("can i use $plug(?:with|on|in) $inlet")

    fun read(text: String): Move.Tell? {
        val question = text.lowercase()
        val match = fits.matchEntire(question) ?: use.matchEntire(question) ?: return null
        val from = names.getValue(match.groupValues[1])
        val to = names.getValue(match.groupValues[2])
        return when {
            from == to -> Move.Tell("Yes, a $from plug fits a $to port.")
            from == "NACS" || to == "NACS" ->
                Move.Tell("That depends on the car and adapter. Check the car's manual.")
            (from == "Type 2" && to == "CCS2") || (from == "J1772" && to == "CCS1") ->
                Move.Tell("Yes, a $from plug fits a $to port for AC charging only.")
            else -> Move.Tell("No, a $from plug does not fit a $to port without an adapter.")
        }
    }
}
