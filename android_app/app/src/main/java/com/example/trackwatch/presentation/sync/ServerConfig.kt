package com.example.trackwatch.presentation.sync

/**
 * Configuration réseau centralisée pour tous les modes (LOCAL, SMART, CONTINU).
 *
 * Exemples de BASE_URL :
 * - ngrok gratuit (domaine statique) : "https://ton-domaine-fixe.ngrok-free.app"
 * - Cloudflare Tunnel nommé          : "https://api.ton-domaine.fr"
 * - Réseau Wi-Fi local (dev)         : "http://192.168.1.56:8000"
 */
object ServerConfig {
    const val BASE_URL = "https://ample-uncolored-banister.ngrok-free.dev"

    // Doit correspondre à TRACKWATCH_API_KEY dans le fichier .env côté PC (laisser vide en dev local sans clé)
    const val API_KEY = "1Ahu2jscoj7S9apdwjcnIOJD2232"

    const val ENDPOINT_TRAINING = "/api/upload/training"
    const val ENDPOINT_ANALYZE = "/api/upload/analyze"
    const val ENDPOINT_CONTINUOUS = "/api/upload/continuous"

    fun buildUrl(endpoint: String): String {
        val base = BASE_URL.trimEnd('/')
        val path = if (endpoint.startsWith("/")) endpoint else "/$endpoint"
        return "$base$path"
    }
}
