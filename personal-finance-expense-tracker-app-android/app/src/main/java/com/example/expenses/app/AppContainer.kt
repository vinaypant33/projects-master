// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app

import android.content.Context
import com.example.expenses.app.data.AppDatabase
import com.example.expenses.app.data.ExpenseRepository

/** Manual dependency wiring. */
class AppContainer(val context: Context) {
    val db: AppDatabase by lazy { AppDatabase.create(context) }
    val repository: ExpenseRepository by lazy { ExpenseRepository(db) }
}
