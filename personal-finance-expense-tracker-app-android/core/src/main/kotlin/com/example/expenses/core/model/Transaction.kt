package com.example.expenses.core.model

import java.time.LocalDate

enum class Kind { EXPENSE, INCOME }

data class Category(val id: String, val name: String, val kind: Kind = Kind.EXPENSE, val colorHex: String = "#607D8B")

/**
 * One entry in the ledger. [amount] is always positive; [kind] says which way
 * the money went. Transfers between own accounts are not modelled.
 */
data class Transaction(
    val id: String,
    val date: LocalDate,
    val amount: Money,
    val kind: Kind,
    val categoryId: String,
    val payee: String = "",
    val note: String = "",
    val recurringId: String? = null,
) {
    init {
        require(amount.minor > 0) { "amount must be positive; use kind for direction" }
    }

    /** Positive for income, negative for spending. */
    val signed: Money get() = if (kind == Kind.INCOME) amount else -amount
}

/** Default categories shipped with the app. */
object DefaultCategories {
    val all = listOf(
        Category("salary", "Salary", Kind.INCOME, "#2E7D32"),
        Category("other-income", "Other income", Kind.INCOME, "#66BB6A"),
        Category("rent", "Rent", Kind.EXPENSE, "#5D4037"),
        Category("groceries", "Groceries", Kind.EXPENSE, "#43A047"),
        Category("dining", "Eating out", Kind.EXPENSE, "#FB8C00"),
        Category("transport", "Transport", Kind.EXPENSE, "#1E88E5"),
        Category("utilities", "Bills & utilities", Kind.EXPENSE, "#8E24AA"),
        Category("shopping", "Shopping", Kind.EXPENSE, "#D81B60"),
        Category("health", "Health", Kind.EXPENSE, "#E53935"),
        Category("entertainment", "Entertainment", Kind.EXPENSE, "#00ACC1"),
        Category("subscriptions", "Subscriptions", Kind.EXPENSE, "#3949AB"),
        Category("other", "Other", Kind.EXPENSE, "#757575"),
    )
    val byId = all.associateBy { it.id }
}
