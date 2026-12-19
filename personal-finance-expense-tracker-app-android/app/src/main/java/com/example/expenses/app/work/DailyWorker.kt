// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app.work

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.example.expenses.app.ExpenseApp
import com.example.expenses.app.R
import com.example.expenses.core.budget.BudgetCalculator
import com.example.expenses.core.budget.BudgetLevel
import com.example.expenses.core.model.DefaultCategories
import kotlinx.coroutines.flow.first
import java.time.LocalDate
import java.time.YearMonth
import java.util.concurrent.TimeUnit

/**
 * Once a day: add recurring entries that fell due, then warn about budgets
 * that are over, or on pace to go over, this month.
 */
class DailyWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val repo = (applicationContext as ExpenseApp).container.repository
        repo.generateRecurring()
        val today = LocalDate.now()
        val overview = BudgetCalculator().overview(repo.budgets().first(), YearMonth.from(today),
            repo.transactions().first(), today)
        val alerts = overview.statuses.filter { it.level == BudgetLevel.OVER || it.level == BudgetLevel.ON_PACE_TO_OVERSPEND }
        if (alerts.isNotEmpty()) notify(alerts.joinToString("\n") { s ->
            val name = DefaultCategories.byId[s.budget.categoryId]?.name ?: s.budget.categoryId
            if (s.level == BudgetLevel.OVER) "$name: over by ${(s.spent - s.available).format()}"
            else "$name: on pace for ${s.projected.format()} of ${s.available.format()}"
        })
        return Result.success()
    }

    private fun notify(text: String) {
        if (ContextCompat.checkSelfPermission(applicationContext, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED) return
        val manager = applicationContext.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(CHANNEL,
            applicationContext.getString(R.string.budget_channel), NotificationManager.IMPORTANCE_DEFAULT))
        val n = NotificationCompat.Builder(applicationContext, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_dialog_alert)
            .setContentTitle("Budget check")
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentText(text.lineSequence().first())
            .build()
        NotificationManagerCompat.from(applicationContext).notify(1, n)
    }

    companion object {
        private const val CHANNEL = "budgets"

        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<DailyWorker>(1, TimeUnit.DAYS).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork("daily", ExistingPeriodicWorkPolicy.KEEP, request)
        }
    }
}
