package `in`.wheels.axiomw

import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Lightbulb
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Speed
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import `in`.wheels.axiomw.feature.range.RangeScreen
import `in`.wheels.axiomw.feature.settings.SettingsScreen
import `in`.wheels.axiomw.feature.status.StatusScreen
import `in`.wheels.axiomw.feature.tips.TipsScreen

/**
 * Top-level Composition root: BottomNavBar + four destinations.
 */
@Composable
fun AxiomWApp() {
    val nav = rememberNavController()
    val backStackEntry by nav.currentBackStackEntryAsState()
    val currentRoute = backStackEntry?.destination?.route ?: NavRoutes.Status

    Scaffold(
        bottomBar = {
            NavigationBar {
                NavRoutes.all.forEach { route ->
                    NavigationBarItem(
                        selected = backStackEntry?.destination?.hierarchy?.any { it.route == route.path } == true,
                        onClick = {
                            nav.navigate(route.path) {
                                launchSingleTop = true
                                restoreState = true
                                popUpTo(NavRoutes.Status) { saveState = true }
                            }
                        },
                        icon = { Icon(route.icon, contentDescription = null) },
                        label = { Text(stringResource(route.labelRes)) },
                    )
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = nav,
            startDestination = NavRoutes.Status,
            modifier = Modifier.padding(padding),
        ) {
            composable(NavRoutes.Status) { StatusScreen() }
            composable(NavRoutes.Range) { RangeScreen() }
            composable(NavRoutes.Tips) { TipsScreen() }
            composable(NavRoutes.Settings) { SettingsScreen() }
        }
    }
}

private object NavRoutes {
    const val Status = "status"
    const val Range = "range"
    const val Tips = "tips"
    const val Settings = "settings"

    data class Entry(val path: String, val labelRes: Int, val icon: ImageVector)

    val all: List<Entry> = listOf(
        Entry(Status, R.string.tab_status, Icons.Filled.Build),
        Entry(Range, R.string.tab_range, Icons.Filled.Speed),
        Entry(Tips, R.string.tab_tips, Icons.Filled.Lightbulb),
        Entry(Settings, R.string.tab_settings, Icons.Filled.Settings),
    )
}
