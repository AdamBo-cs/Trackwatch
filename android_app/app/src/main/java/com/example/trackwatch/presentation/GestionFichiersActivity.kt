package com.example.trackwatch.presentation

import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import com.example.trackwatch.presentation.sync.FileUploader
import com.example.trackwatch.presentation.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class GestionFichiersActivity : ComponentActivity() {

    private lateinit var tvStatus: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            setBackgroundColor(Color.parseColor("#121212"))
        }

        tvStatus = TextView(this).apply {
            text = "Synchro auto active\n(ou manuelle ci-dessous)"
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setPadding(0, 0, 0, 30)
        }

        val btnSync = Button(this).apply {
            text = "SYNCHRONISER"
            setBackgroundColor(Color.parseColor("#2980b9"))
            setTextColor(Color.WHITE)
            setOnClickListener { synchroniserFichiers() }
        }

        layout.addView(tvStatus)
        layout.addView(btnSync)
        setContentView(layout)
    }

    private fun synchroniserFichiers() {
        val files = filesDir.listFiles { _, name -> name.endsWith(".csv") }
        if (files == null || files.isEmpty()) {
            Toast.makeText(this, "Aucun fichier à envoyer", Toast.LENGTH_SHORT).show()
            return
        }

        tvStatus.text = "Synchronisation en cours...\n(${files.size} fichiers trouvés)"

        CoroutineScope(Dispatchers.IO).launch {
            val res = FileUploader.syncStandardFiles(this@GestionFichiersActivity)
            if (res.failed > 0) {
                SyncScheduler.enqueue(this@GestionFichiersActivity)
            }
            withContext(Dispatchers.Main) {
                tvStatus.text = "Synchronisation terminée.\nEnvoyés : ${res.sent} | Erreurs : ${res.failed}"
            }
        }
    }
}