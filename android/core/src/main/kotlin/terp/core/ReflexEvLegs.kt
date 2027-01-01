package terp.core

import java.math.BigDecimal
import java.math.MathContext
import java.math.RoundingMode

internal object EvLegs {
    data class Plan(
        val legsKm: List<BigDecimal>,
        val addedPercent: List<BigDecimal>,
        val chargingMinutes: Int?,
        val drivingMinutes: Int?
    ) {
        val totalMinutes = if (chargingMinutes != null && drivingMinutes != null)
            chargingMinutes + drivingMinutes else null
    }

    fun plan(
        distanceKm: BigDecimal, fullRangeKm: BigDecimal, nowPercent: BigDecimal,
        reservePercent: BigDecimal, targetPercent: BigDecimal, batteryKwh: BigDecimal? = null,
        powerKw: BigDecimal? = null, averageKmh: BigDecimal? = null
    ): Plan? {
        if (distanceKm.signum() <= 0 || distanceKm > 10000.toBigDecimal()) return null
        if (fullRangeKm.signum() <= 0 || fullRangeKm > 2000.toBigDecimal()) return null
        if (reservePercent.signum() < 0 || nowPercent <= reservePercent || nowPercent > 100.toBigDecimal()) return null
        if (targetPercent <= reservePercent || targetPercent > 80.toBigDecimal()) return null
        if (batteryKwh != null && batteryKwh !in BigDecimal.ONE..300.toBigDecimal()) return null
        if (powerKw != null && powerKw !in BigDecimal.ONE..1000.toBigDecimal()) return null
        if (averageKmh != null && averageKmh !in BigDecimal.ONE..250.toBigDecimal()) return null

        val first = distanceKm.min((nowPercent - reservePercent) * fullRangeKm.movePointLeft(2))
        val subsequent = (targetPercent - reservePercent) * fullRangeKm.movePointLeft(2)
        val legs = mutableListOf(first)
        val added = mutableListOf<BigDecimal>()
        var remaining = distanceKm - first
        while (remaining.signum() > 0) {
            if (added.size == 12) return null
            val leg = remaining.min(subsequent)
            legs.add(leg)
            added.add(leg.movePointRight(2).divide(fullRangeKm, MathContext.DECIMAL128))
            remaining -= leg
        }

        // Use the exact distance covered by purchased energy and round only once for the trip.
        val charging = if (batteryKwh != null && powerKw != null) {
            ((distanceKm - first) * batteryKwh * 60.toBigDecimal())
                .divide(fullRangeKm * powerKw, 0, RoundingMode.CEILING).toInt()
        } else null
        val driving = averageKmh?.let {
            (distanceKm * 60.toBigDecimal()).divide(it, 0, RoundingMode.HALF_UP).toInt()
        }
        return Plan(legs, added, charging, driving)
    }
}

internal object ReflexEvLegs {
    private val kmPerMile = "1.609344".toBigDecimal()
    private const val NUMBER = """(\d+(?:\.\d+)?)"""
    private const val DISTANCE = """$NUMBER ?(km|kilometres?|kilometers?|mi|miles?)"""
    private const val PERCENT = """$NUMBER ?(?:%|per ?cent)"""
    private const val JOIN = """(?:, ?| )(?:and )?"""
    private val request = Regex(
        "^plan (?:ev )?charging for $DISTANCE$JOIN" +
            "with $DISTANCE (?:of )?(?:full )?range$JOIN" +
            "(?:starting )?at $PERCENT$JOIN(?:keep|reserve) $PERCENT(?: in reserve)?"
    )
    private val option = Regex(
        "$JOIN(?:charge to $PERCENT|(?:with |at )?$NUMBER ?(kwh|kw|km/h|mph))"
    )

    fun read(text: String): Move.Tell? {
        if (text.length > 320) return null
        val s = text.lowercase()
        val match = request.find(s) ?: return null
        val (distance, unit, range, rangeUnit, now, reserve) = match.destructured
        var target: BigDecimal? = null
        var battery: BigDecimal? = null
        var power: BigDecimal? = null
        var speed: BigDecimal? = null
        var offset = match.range.last + 1
        while (offset < s.length) {
            val extra = option.matchAt(s, offset) ?: return null
            val (percent, amount, symbol) = extra.destructured
            val value = (percent + amount).toBigDecimal()
            when (symbol) {
                "" -> if (target == null) target = value else return null
                "kwh" -> if (battery == null) battery = value else return null
                "kw" -> if (power == null) power = value else return null
                "km/h", "mph" -> if (speed == null) speed = value * scale(symbol) else return null
            }
            offset = extra.range.last + 1
        }

        val distanceScale = scale(unit)
        val plan = EvLegs.plan(
            distance.toBigDecimal() * distanceScale, range.toBigDecimal() * scale(rangeUnit),
            now.toBigDecimal(), reserve.toBigDecimal(), target ?: 80.toBigDecimal(), battery, power, speed
        ) ?: return null
        return Move.Tell(buildString {
            if (target == null) append("Using the default charge target of 80%. ")
            if (plan.addedPercent.isEmpty()) append("No charging stop needed. ")
            val label = if (unit.startsWith("mi")) "miles" else "km"
            for ((index, km) in plan.legsKm.withIndex()) {
                val length = km.divide(distanceScale, MathContext.DECIMAL128)
                append("Drive ${number(length)} $label")
                val add = plan.addedPercent.getOrNull(index)
                if (add != null) append(", then add ${number(add)}% of battery capacity")
                append(". ")
            }
            plan.chargingMinutes?.let { append("Charging time is ${duration(it)}. ") }
            plan.drivingMinutes?.let { append("Driving time is ${duration(it)}. ") }
            plan.totalMinutes?.let { append("Total time is ${duration(it)}. ") }
            append("Check that there are chargers near those points.")
        })
    }

    private fun scale(unit: String) = if (unit.startsWith("m")) kmPerMile else BigDecimal.ONE

    private fun number(value: BigDecimal): String {
        val rounded = if (value < BigDecimal.ONE) value.round(MathContext(3, RoundingMode.HALF_UP))
            else value.setScale(2, RoundingMode.HALF_UP)
        return rounded.stripTrailingZeros().toPlainString()
    }

    private fun duration(minutes: Int): String {
        val hours = minutes / 60
        val rest = minutes % 60
        return buildList {
            if (hours > 0) add(if (hours == 1) "1 hour" else "$hours hours")
            if (rest > 0 || hours == 0) add(if (rest == 1) "1 minute" else "$rest minutes")
        }.joinToString(" ")
    }
}
