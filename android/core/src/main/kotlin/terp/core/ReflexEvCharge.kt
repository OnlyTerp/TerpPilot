package terp.core

import java.math.BigDecimal
import java.math.RoundingMode

internal object ReflexEvCharge {
    private const val NUMBER = """([0-9]+(?:\.[0-9]+)?)"""
    private val question = Regex(
        """how long (?:does it take )?to charge (?:a |my )?$NUMBER ?kwh (?:battery )?""" +
            """from $NUMBER(?: ?(?:%|percent))? to $NUMBER ?(?:%|percent) at $NUMBER ?kw[?.]?""",
        RegexOption.IGNORE_CASE
    )
    private val ABOVE_80_FACTOR = BigDecimal("0.5")
    private val taperStart = 80.toBigDecimal()

    fun read(text: String): Move.Tell? {
        val match = question.matchEntire(text) ?: return null
        val (capacity, from, to, power) = match.groupValues.drop(1).map { it.toBigDecimal() }
        if (capacity !in BigDecimal.ONE..300.toBigDecimal() || power !in BigDecimal.ONE..1000.toBigDecimal()) return null
        if (from < BigDecimal.ZERO || from >= to || to > 100.toBigDecimal()) return null

        val slowsDown = power > 22.toBigDecimal() && to > taperStart
        val slow = if (slowsDown) to - maxOf(from, taperStart) else BigDecimal.ZERO
        val normal = to - from - slow
        // Express both segments at full power so only the final minute count is rounded.
        val equivalentEnergy = capacity * (normal + slow.divide(ABOVE_80_FACTOR)).movePointLeft(2)
        val minutes = (equivalentEnergy * 60.toBigDecimal()).divide(power, 0, RoundingMode.CEILING).toInt()
        val answer = "About ${duration(minutes)}."
        return if (slowsDown) Move.Tell("$answer This assumes half speed above 80%. Your car may be slower.")
        else Move.Tell(answer)
    }

    private fun duration(minutes: Int): String {
        val hours = minutes / 60
        val rest = minutes % 60
        return buildList {
            if (hours > 0) add(if (hours == 1) "1 hour" else "$hours hours")
            if (rest > 0) add(if (rest == 1) "1 minute" else "$rest minutes")
        }.joinToString(" ")
    }
}
