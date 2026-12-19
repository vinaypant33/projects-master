// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app

import android.app.Application
import com.example.expenses.app.work.DailyWorker

class ExpenseApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        DailyWorker.schedule(this)
    }
}
