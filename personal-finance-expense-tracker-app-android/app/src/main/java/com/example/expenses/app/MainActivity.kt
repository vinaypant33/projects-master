// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.expenses.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.example.expenses.app.ui.BudgetsScreen
import com.example.expenses.app.ui.EditTransactionScreen
import com.example.expenses.app.ui.HomeScreen
import com.example.expenses.app.ui.TransactionsScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val container = (application as ExpenseApp).container
        setContent {
            MaterialTheme {
                val nav = rememberNavController()
                val current by nav.currentBackStackEntryAsState()
                val tabs = listOf("home" to "Overview", "transactions" to "Entries", "budgets" to "Budgets")
                Scaffold(bottomBar = {
                    NavigationBar {
                        for ((route, label) in tabs) {
                            NavigationBarItem(
                                selected = current?.destination?.route == route,
                                onClick = { nav.navigate(route) { launchSingleTop = true; popUpTo("home") } },
                                icon = {},
                                label = { Text(label) },
                            )
                        }
                    }
                }) { padding ->
                    NavHost(nav, startDestination = "home", modifier = Modifier.padding(padding)) {
                        composable("home") { HomeScreen(container) }
                        composable("budgets") { BudgetsScreen(container) }
                        composable("transactions") {
                            TransactionsScreen(container, onAdd = { nav.navigate("edit/new") }, onOpen = { nav.navigate("edit/$it") })
                        }
                        composable("edit/{id}") { entry ->
                            EditTransactionScreen(container, entry.arguments?.getString("id").orEmpty(), onDone = { nav.popBackStack() })
                        }
                    }
                }
            }
        }
    }
}
