package com.example.trackwatch.presentation.continuous

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.example.trackwatch.presentation.sync.FileUploader
import com.example.trackwatch.presentation.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Écran dédié au mode continu (enregistrement automatique d'une séance d'1 h
 * avec écran éteint possible + synchronisation vers /api/upload/continuous).
 */
class ContinuousModeActivity : ComponentActivity() {

    private lateinit var tvStatus: TextView
    private lateinit var btnToggle: Button
    private val uiHandler = Handler(Looper.getMainLooper())

    private val refreshRunnable = object : Runnable {
        override fun run() {
            rafraichirUi()
            uiHandler.postDelayed(this, 1000L)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setBackgroundColor(Color.parseColor("#121212"))
            setPadding(16, 16, 16, 16)
        }

        tvStatus = TextView(this).apply {
            text = "MODE CONTINU\nPrêt"
            setTextColor(Color.WHITE)
            textSize = 11f
            gravity = Gravity.CENTER
            setPadding(0, 0, 0, 12)
        }

        btnToggle = Button(this).apply {
            text = "DÉMARRER"
            textSize = 12f
            setBackgroundColor(Color.parseColor("#2E7D32"))
            setTextColor(Color.WHITE)
            setOnClickListener { basculerService() }
        }

        val btnSync = Button(this).apply {
            text = "SYNC CONTINU"
            textSize = 11f
            setBackgroundColor(Color.parseColor("#1565C0"))
            setTextColor(Color.WHITE)
            setOnClickListener { synchroniserFichiersContinus() }
        }

        val btnRetour = Button(this).apply {
            text = "RETOUR"
            textSize = 11f
            setOnClickListener { finish() }
        }

        layout.addView(tvStatus)
        layout.addView(btnToggle)
        layout.addView(btnSync)
        layout.addView(btnRetour)
        setContentView(layout)

        demanderPermissionsManquantes()
    }

    private fun demanderPermissionsManquantes() {
        val requises = mutableListOf(Manifest.permission.BODY_SENSORS)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            requises.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        val manquantes = requises.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (manquantes.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, manquantes.toTypedArray(), 2001)
        }
    }

    override fun onResume() {
        super.onResume()
        uiHandler.post(refreshRunnable)
    }

    override fun onPause() {
        uiHandler.removeCallbacks(refreshRunnable)
        super.onPause()
    }

    private fun basculerService() {
        val intent = Intent(this, ContinuousSessionService::class.java)
        if (ContinuousSessionService.uiState.running) {
            intent.action = ContinuousSessionService.ACTION_STOP
            startService(intent)
        } else {
            intent.action = ContinuousSessionService.ACTION_START
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
        }
        uiHandler.postDelayed({ rafraichirUi() }, 300L)
    }

    private fun rafraichirUi() {
        val st = ContinuousSessionService.uiState
        val count = ContinuousSessionService.getOutputDir(this)
            .listFiles { _, n -> n.endsWith(".csv") && !n.endsWith(".tmp") }?.size ?: 0
        val hrText = if (st.lastHeartRate > 0) "${st.lastHeartRate} bpm" else "-"
        tvStatus.text = "CONTINU: ${st.stateLabel}\nSéries: $count | Exo: ${st.lastExercise}\nHR: $hrText | E: ${"%.2f".format(st.lastEnergy)}"
        btnToggle.text = if (st.running) "ARRÊTER" else "DÉMARRER"
        btnToggle.setBackgroundColor(
            if (st.running) Color.parseColor("#C62828") else Color.parseColor("#2E7D32")
        )
    }

    private fun synchroniserFichiersContinus() {
        val files = ContinuousSessionService.getOutputDir(this)
            .listFiles { _, name -> name.endsWith(".csv") && !name.endsWith(".tmp") }
        if (files == null || files.isEmpty()) {
            Toast.makeText(this, "Aucune série continue à envoyer", Toast.LENGTH_SHORT).show()
            return
        }

        Toast.makeText(this, "Envoi de ${files.size} série(s)...", Toast.LENGTH_SHORT).show()

        CoroutineScope(Dispatchers.IO).launch {
            val res = FileUploader.syncContinuousFiles(this@ContinuousModeActivity)
            if (res.failed > 0) {
                SyncScheduler.enqueue(this@ContinuousModeActivity)
            }
            withContext(Dispatchers.Main) {
                Toast.makeText(
                    this@ContinuousModeActivity,
                    "Sync continu: ${res.sent} OK / ${res.failed} err",
                    Toast.LENGTH_LONG
                ).show()
                rafraichirUi()
            }
        }
    }
}
