package com.example.trackwatch.presentation

import android.content.Context

data class ExoConfig(
    val nom: String,
    val poidsDefaut: Int,
    val pas: Int,
    val isManual: Boolean = false
)

/**
 * Catalogue partagé des exercices avec poids par défaut, pas d'incrément
 * et mémorisation du dernier poids utilisé par exercice.
 */
object ExercisePresets {
    private const val PREFS_NAME = "trackwatch_last_weights"

    val ALL: List<ExoConfig> = listOf(
        ExoConfig("Defaut", 0, 1),
        ExoConfig("Squat", 60, 5),
        ExoConfig("Benchpress", 60, 5),
        ExoConfig("Curlbiceps", 12, 1),
        ExoConfig("RDL", 50, 5),
        ExoConfig("Hipthrust", 40, 5),
        ExoConfig("Inclinedbenchpress", 25, 1),
        ExoConfig("Lateralraise", 10, 2),
        ExoConfig("Latpulldown", 70, 2),
        ExoConfig("Militarypress", 16, 2),
        ExoConfig("Onearmdumbellrow", 26, 2),
        ExoConfig("Overheadtricepsextension", 36, 2),
        ExoConfig("Pecfly", 70, 5),
        ExoConfig("Reardelt", 50, 5),
        ExoConfig("Underhandtricepsextension", 36, 2),
        ExoConfig("Barbellrow", 50, 2),
        ExoConfig("Legcurl", 60, 5, isManual = true),
        ExoConfig("Legextension", 60, 5, isManual = true),
        ExoConfig("Adductor", 40, 5, isManual = true),
        ExoConfig("Abdo", 40, 5, isManual = true),
    )

    val CONTINUOUS_LIST: List<ExoConfig> = ALL.filter { !it.isManual }

    fun findByName(name: String, list: List<ExoConfig> = ALL): ExoConfig {
        return list.firstOrNull { it.nom.equals(name, ignoreCase = true) } ?: list.first()
    }

    fun getLastOrDefaultWeight(context: Context, exerciseName: String): Int {
        val cfg = findByName(exerciseName)
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val key = cfg.nom.lowercase()
        return if (prefs.contains(key)) prefs.getInt(key, cfg.poidsDefaut) else cfg.poidsDefaut
    }

    fun saveLastWeight(context: Context, exerciseName: String, weightKg: Int) {
        val cfg = findByName(exerciseName)
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.edit().putInt(cfg.nom.lowercase(), weightKg).apply()
    }
}
