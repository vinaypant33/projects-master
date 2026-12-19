// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app

import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.MaterialTheme
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.fieldservice.app.location.LocationTrackingService
import com.example.fieldservice.app.ui.JobDetailScreen
import com.example.fieldservice.app.ui.JobListScreen
import com.example.fieldservice.app.ui.RouteMapScreen

class MainActivity : ComponentActivity() {

    private val askPermissions = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
        if (granted[Manifest.permission.ACCESS_FINE_LOCATION] == true) LocationTrackingService.start(this)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val container = (application as FieldServiceApp).container
        setContent {
            MaterialTheme {
                val nav = rememberNavController()
                NavHost(nav, startDestination = "jobs") {
                    composable("jobs") {
                        JobListScreen(
                            container = container,
                            onOpen = { nav.navigate("job/$it") },
                            onStartShift = {
                                askPermissions.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION,
                                    Manifest.permission.POST_NOTIFICATIONS))
                            },
                            onEndShift = { LocationTrackingService.stop(this@MainActivity) },
                            onMap = { nav.navigate("map") },
                        )
                    }
                    composable("map") {
                        RouteMapScreen(container, onBack = { nav.popBackStack() })
                    }
                    composable("job/{id}") { entry ->
                        JobDetailScreen(container, entry.arguments?.getString("id").orEmpty(), onBack = { nav.popBackStack() })
                    }
                }
            }
        }
    }
}
