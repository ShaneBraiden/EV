package `in`.wheels.axiomw

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import `in`.wheels.axiomw.ui.theme.AxiomWTheme

/**
 * Single-Activity host for the AXIOM-W Compose stub.
 *
 * Material 3 + supabase-kt v3 + a 4-screen BottomNavBar (Status/Range/Tips/
 * Settings). No background sync, no FCM, no biometric auth, no Bluetooth-OBD —
 * mobile is a stub by design (PLAN.md §2).
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            AxiomWTheme {
                AxiomWApp()
            }
        }
    }
}
