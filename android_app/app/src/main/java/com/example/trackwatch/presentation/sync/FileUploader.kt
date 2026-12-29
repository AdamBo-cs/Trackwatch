package com.example.trackwatch.presentation.sync

import android.content.Context
import com.example.trackwatch.presentation.continuous.ContinuousSessionService
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

data class SyncResult(
    val sent: Int = 0,
    val failed: Int = 0
)

/**
 * Client HTTP/HTTPS commun à tous les modes de capture.
 * Compatible ngrok gratuit (header ngrok-skip-browser-warning), Cloudflare Tunnel et LAN.
 */
object FileUploader {

    private const val CONNECT_TIMEOUT_MS = 8000
    private const val READ_TIMEOUT_MS = 20000

    fun uploadFile(file: File, endpoint: String): Boolean {
        return try {
            val conn = (URL(ServerConfig.buildUrl(endpoint)).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = CONNECT_TIMEOUT_MS
                readTimeout = READ_TIMEOUT_MS
                setRequestProperty("File-Name", file.name)
                setRequestProperty("Content-Type", "application/octet-stream")
                setRequestProperty("ngrok-skip-browser-warning", "true")
                if (ServerConfig.API_KEY.isNotBlank()) {
                    setRequestProperty("X-API-Key", ServerConfig.API_KEY)
                }
            }
            conn.outputStream.use { out ->
                file.inputStream().use { inp ->
                    inp.copyTo(out)
                }
            }
            val code = conn.responseCode
            conn.disconnect()
            code in 200..299
        } catch (e: Exception) {
            e.printStackTrace()
            false
        }
    }

    /** Envoie les CSV LOCAL et SMART présents dans filesDir. */
    fun syncStandardFiles(context: Context): SyncResult {
        val files = context.filesDir.listFiles { _, name -> name.endsWith(".csv") } ?: return SyncResult()
        var ok = 0
        var ko = 0
        for (file in files) {
            val isSmart = file.name.contains("KG") && file.name.contains("REPS")
            val endpoint = if (isSmart) ServerConfig.ENDPOINT_ANALYZE else ServerConfig.ENDPOINT_TRAINING
            if (uploadFile(file, endpoint)) {
                ok++
                file.delete()
            } else {
                ko++
            }
        }
        return SyncResult(sent = ok, failed = ko)
    }

    /** Envoie les CSV du mode continu présents dans filesDir/continuous/. */
    fun syncContinuousFiles(context: Context): SyncResult {
        val files = ContinuousSessionService.getOutputDir(context)
            .listFiles { _, name -> name.endsWith(".csv") && !name.endsWith(".tmp") }
            ?: return SyncResult()
        var ok = 0
        var ko = 0
        for (file in files) {
            if (uploadFile(file, ServerConfig.ENDPOINT_CONTINUOUS)) {
                ok++
                file.delete()
            } else {
                ko++
            }
        }
        return SyncResult(sent = ok, failed = ko)
    }

    /** Envoie l'ensemble des fichiers en attente (LOCAL, SMART et CONTINU). */
    fun syncAllPendingFiles(context: Context): SyncResult {
        val rStd = syncStandardFiles(context)
        val rCont = syncContinuousFiles(context)
        return SyncResult(sent = rStd.sent + rCont.sent, failed = rStd.failed + rCont.failed)
    }
}
