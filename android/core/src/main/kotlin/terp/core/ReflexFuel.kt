package terp.core

import java.math.BigDecimal
import java.math.RoundingMode.HALF_UP

internal object ReflexFuel {
    private const val NUMBER = """[0-9]+(?:\.[0-9]+)?"""
    private const val LITRES = "(?:l|litres?|liters?)"
    private const val PER_LITRE = "(?:a|per) (?:litre|liter)"
    private const val RATE = "($NUMBER) ?($LITRES(?: per | ?/ ?)100(?: ?km)?|us mpg|uk mpg)"
    private const val PRICE = "([$] ?$NUMBER|$NUMBER(?: cents?)?) $PER_LITRE"
    private const val NOTE = "Fuel only, excluding time and wear."
    private val trip = Regex("how much fuel for ($NUMBER) ?km at $RATE(?: at $PRICE)?")
    private val detour = Regex(
        "is it worth driving ($NUMBER) ?km extra to save ($NUMBER) cents? $PER_LITRE " +
            "on ($NUMBER) ?$LITRES at $RATE and $PRICE"
    )

    fun read(said: String): Move.Tell? {
        if (said.length > 320) return null
        val s = said.lowercase().removeSuffix("?")
        trip.matchEntire(s)?.let { match ->
            val (km, rate, unit, price) = match.destructured
            val fuel = fuel(km, rate, unit) ?: return null
            val litres = fuel.rounded(1)
            if (price.isEmpty()) return Move.Tell("$litres litres. $NOTE")
            val cost = fuel.rounded(2, pricePerLitre(price) ?: return null)
            return Move.Tell("$litres litres, costing $cost. $NOTE")
        }
        val (km, cents, volume, rate, unit, price) = detour.matchEntire(s)?.destructured ?: return null
        val extra = fuel(km, rate, unit) ?: return null
        val discount = volume.toBigDecimal() * cents.toBigDecimal().movePointLeft(2)
        val net = discount * extra.denominator - extra.numerator * (pricePerLitre(price) ?: return null)
        val amount = net.abs().divide(extra.denominator, 2, HALF_UP).toPlainString()
        return when (net.signum()) {
            1 -> Move.Tell("Yes, it's worth it. Net saving of $amount. $NOTE")
            -1 -> Move.Tell("No, it's not worth it. Net loss of $amount. $NOTE")
            else -> Move.Tell("No, you break even. Net saving of $amount. $NOTE")
        }
    }

    private fun pricePerLitre(raw: String): BigDecimal? = when {
        raw.startsWith('$') -> raw.drop(1).trimStart().toBigDecimal()
        ' ' in raw -> raw.substringBefore(' ').toBigDecimal().movePointLeft(2)
        else -> raw.toBigDecimal().takeIf { it <= 20.toBigDecimal() }
    }

    // Keep the exact ratio until display, including when MPG gives a recurring decimal.
    private data class Fuel(val numerator: BigDecimal, val denominator: BigDecimal) {
        fun rounded(places: Int, price: BigDecimal = BigDecimal.ONE) =
            (numerator * price).divide(denominator, places, HALF_UP).toPlainString()
    }

    private fun fuel(km: String, rate: String, unit: String): Fuel? {
        val distance = km.toBigDecimal()
        val consumption = rate.toBigDecimal()
        if (consumption.signum() == 0) return null
        val litresPerGallon = when (unit) {
            "us mpg" -> "3.785411784".toBigDecimal()
            "uk mpg" -> "4.54609".toBigDecimal()
            else -> return Fuel((distance * consumption).movePointLeft(2), BigDecimal.ONE)
        }
        return Fuel(distance * litresPerGallon, consumption * "1.609344".toBigDecimal())
    }
}
