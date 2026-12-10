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
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

class GestionFichiersActivity : ComponentActivity() {

    // Adresse IP locale du serveur FastAPI sur le réseau Wi-Fi
    private val SERVER_IP = "192.168.1.56"
    private val SERVER_PORT = "8000"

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
            text = "Prêt pour la synchronisation Wi-Fi"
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
            var successCount = 0
            var errorCount = 0

            for (file in files) {
                // Les fichiers issus du mode SMART contiennent KG et REPS dans leur nom
                val isSmart = file.name.contains("KG") && file.name.contains("REPS")
                val endpoint = if (isSmart) "/api/upload/analyze" else "/api/upload/training"
                val urlString = "http://$SERVER_IP:$SERVER_PORT$endpoint"

                val success = envoyerFichierHTTP(file, urlString)
                if (success) {
                    successCount++
                    file.delete()
                } else {
                    errorCount++
                }
            }

            withContext(Dispatchers.Main) {
                tvStatus.text = "Synchronisation terminée.\nEnvoyés : $successCount | Erreurs : $errorCount"
            }
        }
    }

    private fun envoyerFichierHTTP(file: File, urlString: String): Boolean {
        return try {
            val url = URL(urlString)
            val connection = url.openConnection() as HttpURLConnection
            connection.requestMethod = "POST"
            connection.doOutput = true

            connection.setRequestProperty("File-Name", file.name)
            connection.setRequestProperty("Content-Type", "application/octet-stream")

            connection.outputStream.use { output ->
                file.inputStream().use { input ->
                    input.copyTo(output)
                }
            }

            val responseCode = connection.responseCode
            connection.disconnect()
            responseCode in 200..299
        } catch (e: Exception) {
            e.printStackTrace()
            false
        }
    }
}