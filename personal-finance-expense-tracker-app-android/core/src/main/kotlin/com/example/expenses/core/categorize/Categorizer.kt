package com.example.expenses.core.categorize

import com.example.expenses.core.model.Kind

/** A keyword rule: if any keyword appears in the payee or note, suggest [categoryId]. */
data class KeywordRule(val categoryId: String, val keywords: List<String>, val kind: Kind = Kind.EXPENSE)

data class Suggestion(val categoryId: String, val source: Source) {
    enum class Source { LEARNED, KEYWORD, DEFAULT }
}

/**
 * Suggests a category for a new entry so the user rarely has to pick one.
 *
 * 1. Learned: what the user chose last time for the same payee (after
 *    normalising away order numbers and punctuation).
 * 2. Keyword rules, longest matching keyword first.
 * 3. A default per kind.
 */
class Categorizer(
    private val rules: List<KeywordRule> = DEFAULT_RULES,
    private val defaultExpense: String = "other",
    private val defaultIncome: String = "other-income",
) {
    private val learned = HashMap<String, String>()

    fun suggest(payee: String, note: String = "", kind: Kind = Kind.EXPENSE): Suggestion {
        learned[normalise(payee)]?.let { return Suggestion(it, Suggestion.Source.LEARNED) }
        val text = " " + normalise("$payee $note") + " "
        val match = rules.asSequence()
            .filter { it.kind == kind }
            .flatMap { r -> r.keywords.map { k -> r to k } }
            .filter { (_, k) -> text.contains(" $k ") || (k.length >= 5 && text.contains(k)) }
            .maxByOrNull { (_, k) -> k.length }
        if (match != null) return Suggestion(match.first.categoryId, Suggestion.Source.KEYWORD)
        return Suggestion(if (kind == Kind.INCOME) defaultIncome else defaultExpense, Suggestion.Source.DEFAULT)
    }

    /** Remember the user's choice for this payee. */
    fun learn(payee: String, categoryId: String) {
        val key = normalise(payee)
        if (key.isNotEmpty()) learned[key] = categoryId
    }

    fun learnedCount() = learned.size

    companion object {
        /** "SWIGGY*Order #81723" -> "swiggy order"; "UBER   TRIP 4411" -> "uber trip". */
        fun normalise(text: String): String =
            text.lowercase().replace(Regex("[^a-z ]"), " ").replace(Regex("\\s+"), " ").trim()

        val DEFAULT_RULES = listOf(
            KeywordRule("groceries", listOf("bigbasket", "grocery", "supermarket", "kirana", "dmart", "vegetables", "milk")),
            KeywordRule("dining", listOf("swiggy", "zomato", "restaurant", "cafe", "coffee", "pizza", "biryani")),
            KeywordRule("transport", listOf("uber", "ola", "metro", "petrol", "fuel", "parking", "rapido", "bus")),
            KeywordRule("utilities", listOf("electricity", "bescom", "water bill", "broadband", "internet", "gas", "mobile recharge", "recharge")),
            KeywordRule("rent", listOf("rent", "landlord", "maintenance")),
            KeywordRule("shopping", listOf("amazon", "flipkart", "myntra", "mall", "store")),
            KeywordRule("health", listOf("pharmacy", "medical", "hospital", "clinic", "doctor", "apollo")),
            KeywordRule("entertainment", listOf("movie", "cinema", "pvr", "concert", "games")),
            KeywordRule("subscriptions", listOf("netflix", "spotify", "prime", "hotstar", "youtube premium", "subscription")),
            KeywordRule("salary", listOf("salary", "payroll"), Kind.INCOME),
            KeywordRule("other-income", listOf("interest", "refund", "cashback", "dividend"), Kind.INCOME),
        )
    }
}
