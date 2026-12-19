package com.example.expenses.core.model

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * An amount in minor units (paise for INR). Integer arithmetic means totals
 * never drift the way floating-point rupees do.
 */
@JvmInline
value class Money(val minor: Long) : Comparable<Money> {
    operator fun plus(o: Money) = Money(minor + o.minor)
    operator fun minus(o: Money) = Money(minor - o.minor)
    operator fun unaryMinus() = Money(-minor)
    operator fun times(n: Int) = Money(minor * n)
    override fun compareTo(other: Money) = minor.compareTo(other.minor)

    val isNegative: Boolean get() = minor < 0
    fun abs() = Money(kotlin.math.abs(minor))

    /** this / other as a fraction (0.25 = 25%); 0 when other is zero. */
    fun ratioOf(other: Money): Double = if (other.minor == 0L) 0.0 else minor.toDouble() / other.minor

    /** Multiplies by a fraction, rounding half away from zero to the nearest minor unit. */
    fun scaled(fraction: Double): Money =
        Money(BigDecimal.valueOf(minor).multiply(BigDecimal.valueOf(fraction)).setScale(0, RoundingMode.HALF_UP).toLong())

    /** "1,234.50" with Indian digit grouping (12,34,567.00), no currency symbol. */
    fun format(): String {
        val sign = if (minor < 0) "-" else ""
        val a = kotlin.math.abs(minor)
        val rupees = (a / 100).toString()
        val paise = (a % 100).toString().padStart(2, '0')
        val grouped = if (rupees.length <= 3) rupees else {
            val head = rupees.dropLast(3)
            head.reversed().chunked(2).joinToString(",").reversed() + "," + rupees.takeLast(3)
        }
        return "$sign$grouped.$paise"
    }

    override fun toString() = format()

    companion object {
        val ZERO = Money(0)

        fun of(rupees: Long, paise: Int = 0) = Money(rupees * 100 + if (rupees < 0) -paise else paise)

        /** Parses "1,234.5", "-99", "₹ 2,000.00". Throws on anything else. */
        fun parse(text: String): Money {
            val cleaned = text.trim().replace("₹", "").replace("Rs.", "").replace(",", "").replace(" ", "")
            require(cleaned.matches(Regex("-?\\d+(\\.\\d{1,2})?"))) { "not an amount: '$text'" }
            return Money(BigDecimal(cleaned).movePointRight(2).longValueExact())
        }
    }
}

fun Iterable<Money>.sum(): Money = fold(Money.ZERO) { acc, m -> acc + m }
