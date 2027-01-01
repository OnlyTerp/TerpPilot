package terp.core

import java.math.BigDecimal
import java.text.Normalizer

/** Reads amounts the way people write them: "$12", "12,00 €" and "USD 12.00". It guesses nothing: what it cannot read is no amount. */
internal object Money {
    private val names = mapOf(
        "US$" to "USD", "€" to "EUR", "£" to "GBP", "₹" to "INR", "₩" to "KRW", "원" to "KRW", "₽" to "RUB", "руб" to "RUB", "₺" to "TRY", "TL" to "TRY",
        "zł" to "PLN", "Kč" to "CZK", "A$" to "AUD", "AU$" to "AUD", "C$" to "CAD", "CA$" to "CAD", "NZ$" to "NZD", "HK$" to "HKD", "S$" to "SGD", "R$" to "BRL",
        "NT$" to "TWD", "MX$" to "MXN", "₫" to "VND", "đ" to "VND", "₴" to "UAH", "грн" to "UAH", "₪" to "ILS", "฿" to "THB", "Rp" to "IDR", "円" to "JPY",
        "元" to "CNY", "RMB" to "CNY", "Ft" to "HUF", "lei" to "RON", "ر.س" to "SAR", "د.إ" to "AED", "Rs" to "Rs", "$" to "$", "¥" to "¥", "kr" to "kr")
    private val codes = ("USD EUR GBP AUD NZD CAD CHF JPY CNY INR KRW SEK NOK DKK PLN CZK HUF RON RUB UAH BRL MXN ZAR SGD HKD TWD IDR VND THB ILS AED SAR EGP").split(" ")
    // One sign for several currencies.
    private val shared = mapOf("$" to setOf("USD", "AUD", "CAD", "NZD", "HKD", "SGD", "TWD", "MXN"), "¥" to setOf("JPY", "CNY"), "kr" to setOf("SEK", "NOK", "DKK"))

    private fun any(words: Collection<String>) = words.sortedByDescending { it.length }.joinToString("|") { Regex.escape(it) }
    // "TRY 14 DAYS" is no Turkish price.
    private val before = any(names.keys + codes - setOf("원", "円", "元", "lei", "Ft", "TL", "kr", "руб", "грн", "Kč", "zł"))
    private val after = any(names.keys + codes + "TRY")
    // "$12 100 g" is no twelve thousand. With a kr or a € the space may stand for one.
    private val tight = any(names.keys.filter { it.last() in "$£₹¥₩" })
    private const val TIGHT = """\d{1,3}(?:['’٬]\d{3})+(?:[.,٫]\d{1,2})?|\d{1,3}(?:[.,]\d{2,3})+(?:[.,]\d{1,2})?|\d+(?:[.,٫]\d{1,2})?"""
    private const val NUMBER = """\d{1,3}(?:[ '’٬]\d{3})+(?:[.,٫]\d{1,2})?|\d{1,3}(?:[.,]\d{2,3})+(?:[.,]\d{1,2})?|\d+(?:[.,٫]\d{1,2})?"""
    private val amount = Regex("""(?<![\p{L}\p{N}]|[\p{N}][.,]|(?:^|[^\p{N}])[-−])(?:(?:($tight) ?($TIGHT)|($before) ?($NUMBER))(?![\p{N}]|[.,]\d)|($NUMBER) ?($after)(?![\p{L}\p{N}]))""")
    private val again = Regex("""^ ?(?:/ ?|(?:per|pro|par|por|al|a|an|each|every|all') )(\p{L}+)|^ (monthly|yearly|weekly|daily)\b""", RegexOption.IGNORE_CASE)

    /** Signs and digits of every script in one form, so that a price can be compared. */
    private fun plain(text: String) = Normalizer.normalize(text, Normalizer.Form.NFKC).flat
        .map { if (it.isDigit()) Character.digit(it, 10).digitToChar() else it }.joinToString("")

    fun number(text: String): BigDecimal? {
        val digits = gap.replace(plain(text), "").replace('٫', '.')
        if (!Regex("""\d+(?:[.,]\d+)*""").matches(digits)) return null
        val marks = digits.filter { it == '.' || it == ',' }
        val decimal = when {
            marks.isEmpty() -> null
            marks.toSet().size == 2 -> marks.last()
            marks.length > 1 -> null
            // "1.234" and "1,234" are thousands, "0.125" is not.
            digits.substringAfterLast(marks[0]).length == 3 && !digits.startsWith("0") -> null
            else -> marks[0]
        }
        val whole = if (decimal == null) digits else digits.substringBeforeLast(decimal)
        val groups = whole.split('.', ',')
        // "1.2.3" and "12.10.2026" are no amounts.
        if (groups.size > 1 && (groups.last().length != 3 || groups.first().length > 3 || groups.drop(1).any { it.length !in 2..3 } || decimal != null && decimal in whole)) return null
        return tidy((groups.joinToString("") + if (decimal == null) "" else "." + digits.substringAfterLast(decimal)).toBigDecimal())
    }
    private val gap = Regex("""(?<=\d)[ '’٬](?=\d{3}(?!\d))""")

    // 12, 12.0 and 12.00 are the same amount.
    private fun tidy(value: BigDecimal): BigDecimal {
        val bare = value.stripTrailingZeros()
        return if (bare.scale() <= 0) bare.setScale(0) else bare.setScale(maxOf(2, bare.scale()))
    }

    fun all(text: String): List<Asked.Total> {
        val words = plain(text)
        return amount.findAll(words).mapNotNull { hit ->
            val (a, one, b, two, three, c) = hit.destructured
            val sign = a + b + c
            val value = number(one + two + three) ?: return@mapNotNull null
            val more = again.find(words.substring(hit.range.last + 1))
            Asked.Total(value, names[sign] ?: sign, more?.groupValues?.drop(1)?.firstOrNull { it.isNotEmpty() }?.lowercase().orEmpty())
        }.toList()
    }

    /** One amount in several spellings, or nothing if they say different things. */
    fun one(all: List<Asked.Total>): Asked.Total? = all.reduceOrNull { a, b -> join(a, b) ?: return null }

    fun sameCurrency(a: String, b: String): Boolean {
        if (a.isEmpty() || b.isEmpty()) return false
        return a == b ||
            a in shared && b in shared.getValue(a) ||
            b in shared && a in shared.getValue(b)
    }

    fun periodUnit(per: String): String = when (per.lowercase()) {
        "mo", "month", "months", "monthly", "monat", "mois", "mes", "mese", "maand", "månad", "måned", "miesiąc", "ay", "месяц", "місяць", "bulan", "tháng", "月", "월" -> "month"
        "yr", "year", "years", "yearly", "annum", "jahr", "an", "ano", "año", "anno", "jaar", "år", "rok", "yıl", "год", "рік", "tahun", "năm", "年", "년" -> "year"
        "wk", "week", "weeks", "weekly", "woche", "semaine", "semana", "settimana", "vecka", "uke", "uge", "tydzień", "hafta", "неделю", "тиждень", "minggu", "tuần", "週", "周", "주" -> "week"
        "day", "days", "daily", "tag", "jour", "dia", "día", "giorno", "dag", "dzień", "gün", "день", "hari", "ngày", "日", "일" -> "day"
        else -> per.lowercase()
    }

    private const val LIMIT_NUM = """\d{1,3}(?:[,'’٬]\d{3})+(?:[.,٫]\d{1,2})?|\d+(?:[.,٫]\d{1,2})?"""
    private const val LIMIT_SYM = """US\$|AU\$|A\$|CA\$|C\$|NZ\$|HK\$|S\$|[$€£]"""
    private const val LIMIT_CODE = """USD|AUD|EUR|GBP|CAD|NZD"""
    private const val LIMIT_WORD = """(?:us |australian )?dollars?|euros?|pounds?"""
    private const val LIMIT_BEFORE = """(?:under|below|less than|at most|no more than|not more than|up to|max(?:imum)?(?: of)?|(?:spending |spend )?limit(?: of| is)?|cap(?:ped)? (?:at|of)|budget(?: of| is)?|within|(?:don['’]?t|do not|never) spend more than)\s*:?\s*"""
    private const val LIMIT_AFTER = """\s*(?:max(?:imum)?|limit|budget)\b"""
    private val limitPrefix = Regex(
        """(?<![\p{L}\p{N}])$LIMIT_BEFORE(?:($LIMIT_SYM)\s*($LIMIT_NUM)(?![\p{N}%]|[.,]\d)|($LIMIT_CODE)\s*($LIMIT_NUM)(?![\p{N}%]|[.,]\d)|($LIMIT_NUM)\s*(?:($LIMIT_SYM)|($LIMIT_CODE|$LIMIT_WORD))(?![\p{L}\p{N}%]))""",
        RegexOption.IGNORE_CASE
    )
    private val limitSuffix = Regex(
        """(?<![\p{L}\p{N}])(?:($LIMIT_SYM)\s*($LIMIT_NUM)(?![\p{N}%]|[.,]\d)|($LIMIT_CODE)\s*($LIMIT_NUM)(?![\p{N}%]|[.,]\d)|($LIMIT_NUM)\s*(?:($LIMIT_SYM)|($LIMIT_CODE|$LIMIT_WORD)))$LIMIT_AFTER""",
        RegexOption.IGNORE_CASE
    )
    private val negatedLimit = Regex("""\b(?:not|isn['’]t|aren['’]t)\s+$""", RegexOption.IGNORE_CASE)
    private val rangeTail = Regex("""^\s*(?:[-–—]|to)\s*(?:[$€£]|\d)""", RegexOption.IGNORE_CASE)
    private val limitPeriods = setOf("mo", "month", "months", "monthly", "yr", "year", "years", "yearly", "wk", "week", "weeks", "weekly", "day", "days", "daily")

    private fun limitCurrency(raw: String): String? {
        val t = raw.trim()
        if (t.isEmpty()) return null
        names[t]?.let { return it }
        return when (t.lowercase()) {
            "$", "dollar", "dollars" -> "$"
            "us$", "usd", "us dollar", "us dollars" -> "USD"
            "a$", "au$", "aud", "australian dollar", "australian dollars" -> "AUD"
            "c$", "ca$", "cad" -> "CAD"
            "nz$", "nzd" -> "NZD"
            "hk$", "hkd" -> "HKD"
            "s$", "sgd" -> "SGD"
            "€", "eur", "euro", "euros" -> "EUR"
            "£", "gbp", "pound", "pounds" -> "GBP"
            else -> null
        }
    }

    private fun extractLimits(words: String, regex: Regex, checkPeriod: Boolean): List<Asked.Total> = regex.findAll(words).mapNotNull { hit ->
        if (negatedLimit.containsMatchIn(words.take(hit.range.first))) return@mapNotNull null
        val tail = words.substring(hit.range.last + 1)
        if (rangeTail.containsMatchIn(tail)) return@mapNotNull null
        val (sym1, num1, code1, num2, num3, sym2, word2) = hit.destructured
        val value = number(num1 + num2 + num3) ?: return@mapNotNull null
        val currency = limitCurrency(sym1 + code1 + sym2 + word2) ?: return@mapNotNull null
        val per = if (!checkPeriod) "" else again.find(tail)?.groupValues?.drop(1)
            ?.firstOrNull { it.isNotEmpty() }?.lowercase()?.takeIf { it in limitPeriods }.orEmpty()
        Asked.Total(value, currency, per)
    }.toList()

    /** Parse at most one clear spending limit from the user's spoken words. Returns null if missing or ambiguous. */
    fun limit(spoken: String): Asked.Total? {
        if (spoken.isBlank()) return null
        for (line in spoken.lines().asReversed()) {
            val words = plain(line)
            if (words.isEmpty()) continue
            val found = extractLimits(words, limitPrefix, checkPeriod = true) + extractLimits(words, limitSuffix, checkPeriod = false)
            if (found.isNotEmpty()) return one(found)
        }
        return null
    }

    private fun join(a: Asked.Total, b: Asked.Total): Asked.Total? {
        if (a.amount.compareTo(b.amount) != 0) return null
        val currency = when {
            a.currency == b.currency || b.currency.isEmpty() || b.currency in shared && a.currency in shared.getValue(b.currency) -> a.currency
            a.currency.isEmpty() || a.currency in shared && b.currency in shared.getValue(a.currency) -> b.currency
            else -> return null
        }
        if (a.per != b.per && a.per.isNotEmpty() && b.per.isNotEmpty()) return null
        return a.copy(currency = currency, per = a.per.ifEmpty { b.per })
    }
}
