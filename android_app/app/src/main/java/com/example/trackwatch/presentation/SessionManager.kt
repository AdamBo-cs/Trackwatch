package com.example.trackwatch.presentation

data class SensorPoint(val timestampMs: Long, val x: Float, val y: Float, val z: Float)

data class InterpolatedPoint(
    val timeS: Float,
    var accX: Float, var accY: Float, var accZ: Float,
    var gyrX: Float, var gyrY: Float, var gyrZ: Float
)

/** Stockage en mémoire partagé entre les activités d'une session SMART. */
object SessionManager {
    val rawAcc = mutableListOf<SensorPoint>()
    val rawGyr = mutableListOf<SensorPoint>()

    var processedData: List<InterpolatedPoint>? = null
    var predictedExercise: String = "Defaut"

    fun clear() {
        rawAcc.clear()
        rawGyr.clear()
        processedData = null
        predictedExercise = "Defaut"
    }
}