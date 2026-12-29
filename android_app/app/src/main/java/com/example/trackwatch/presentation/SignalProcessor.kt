package com.example.trackwatch.presentation

import android.content.Context
import org.tensorflow.lite.Interpreter
import java.io.File
import java.io.FileInputStream
import com.example.trackwatch.presentation.sync.SyncScheduler
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.max
import kotlin.math.min

class SignalProcessor(private val context: Context) {

    // Paramètres de fenêtrage alignés sur le pipeline d'entraînement (50 Hz, 4 s, pas 0.8 s)
    private val TARGET_FREQUENCY = 50.0f
    private val WINDOW_SIZE_SEC = 4.0f
    private val STRIDE_SEC = 0.8f

    private val WINDOW_SIZE_PTS = (WINDOW_SIZE_SEC * TARGET_FREQUENCY).toInt()
    private val STRIDE_PTS = (STRIDE_SEC * TARGET_FREQUENCY).toInt()

    private var tflite: Interpreter? = null

    // L'ordre doit rester strictement identique à classes_map.json
    private val EXERCISES = arrayOf("Barbellrow",
    "Benchpress",
    "Curlbiceps",
    "Hipthrust",
    "Inclinedbenchpress",
    "Lateralraise",
    "Latpulldown",
    "Militarypress",
    "Nothing",
    "Onearmdumbellrow",
    "Overheadtricepsextension",
    "Pecfly",
    "RDL",
    "Reardelt",
    "Squat",
    "Underhandtricepsextension")

    init {
        try {
            tflite = Interpreter(loadModelFile(context, "modele_trackwatch.tflite"))
        } catch (e: Exception) {
            e.printStackTrace()
        }
    }

    private fun loadModelFile(context: Context, modelName: String): MappedByteBuffer {
        val fileDescriptor = context.assets.openFd(modelName)
        val inputStream = FileInputStream(fileDescriptor.fileDescriptor)
        val fileChannel = inputStream.channel
        val startOffset = fileDescriptor.startOffset
        val declaredLength = fileDescriptor.declaredLength
        return fileChannel.map(FileChannel.MapMode.READ_ONLY, startOffset, declaredLength)
    }

    fun processWorkout(): Boolean {
        val rawAcc = SessionManager.rawAcc
        val rawGyr = SessionManager.rawGyr

        if (rawAcc.isEmpty() || rawGyr.isEmpty()) return false

        val interpolatedData = interpolateData(rawAcc, rawGyr)

        // Filtrage désactivé : le modèle TFLite déployé est entraîné sur des données non filtrées
        // applyFiltFilt(interpolatedData)

        val predicted = classifyWorkout(interpolatedData)

        SessionManager.processedData = interpolatedData
        SessionManager.predictedExercise = predicted

        return true
    }

    private fun interpolateData(acc: List<SensorPoint>, gyr: List<SensorPoint>): List<InterpolatedPoint> {
        val t0Acc = acc.first().timestampMs
        val t0Gyr = gyr.first().timestampMs
        val t0Global = max(t0Acc, t0Gyr)

        val tMaxAcc = acc.last().timestampMs
        val tMaxGyr = gyr.last().timestampMs
        val tMaxGlobal = min(tMaxAcc, tMaxGyr)

        val durationMs = tMaxGlobal - t0Global
        val numPoints = (durationMs / 1000.0f * TARGET_FREQUENCY).toInt()
        val dtMs = (1000.0f / TARGET_FREQUENCY)

        val result = mutableListOf<InterpolatedPoint>()

        for (i in 0 until numPoints) {
            val targetTimeMs = t0Global + (i * dtMs).toLong()
            val timeS = (targetTimeMs - t0Global) / 1000.0f

            val (ax, ay, az) = linearInterpolate1D(acc, targetTimeMs)
            val (gx, gy, gz) = linearInterpolate1D(gyr, targetTimeMs)

            result.add(InterpolatedPoint(timeS, ax, ay, az, gx, gy, gz))
        }
        return result
    }

    private fun linearInterpolate1D(sensorData: List<SensorPoint>, targetTime: Long): FloatArray {
        var p1 = sensorData.first()
        var p2 = sensorData.last()

        for (i in 0 until sensorData.size - 1) {
            if (sensorData[i].timestampMs <= targetTime && sensorData[i + 1].timestampMs >= targetTime) {
                p1 = sensorData[i]
                p2 = sensorData[i + 1]
                break
            }
        }

        if (p1.timestampMs == p2.timestampMs) return floatArrayOf(p1.x, p1.y, p1.z)

        val ratio = (targetTime - p1.timestampMs).toFloat() / (p2.timestampMs - p1.timestampMs).toFloat()
        val x = p1.x + ratio * (p2.x - p1.x)
        val y = p1.y + ratio * (p2.y - p1.y)
        val z = p1.z + ratio * (p2.z - p1.z)

        return floatArrayOf(x, y, z)
    }

    private fun applyFiltFilt(data: List<InterpolatedPoint>) {
        val b = floatArrayOf(0.04658291f, 0.18633162f, 0.27949744f, 0.18633162f, 0.04658291f)
        val a = floatArrayOf(1.0f, -0.7820952f, 0.67997853f, -0.1826757f, 0.03011887f)

        fun filterArray(input: FloatArray): FloatArray {
            val forward = filterLFilter(b, a, input)
            forward.reverse()
            val backward = filterLFilter(b, a, forward)
            backward.reverse()
            return backward
        }

        val size = data.size
        val accX = FloatArray(size) { data[it].accX }
        val accY = FloatArray(size) { data[it].accY }
        val accZ = FloatArray(size) { data[it].accZ }
        val gyrX = FloatArray(size) { data[it].gyrX }
        val gyrY = FloatArray(size) { data[it].gyrY }
        val gyrZ = FloatArray(size) { data[it].gyrZ }

        val fAccX = filterArray(accX)
        val fAccY = filterArray(accY)
        val fAccZ = filterArray(accZ)
        val fGyrX = filterArray(gyrX)
        val fGyrY = filterArray(gyrY)
        val fGyrZ = filterArray(gyrZ)

        for (i in 0 until size) {
            data[i].accX = fAccX[i]
            data[i].accY = fAccY[i]
            data[i].accZ = fAccZ[i]
            data[i].gyrX = fGyrX[i]
            data[i].gyrY = fGyrY[i]
            data[i].gyrZ = fGyrZ[i]
        }
    }

    private fun filterLFilter(b: FloatArray, a: FloatArray, x: FloatArray): FloatArray {
        val y = FloatArray(x.size)
        val n = b.size
        for (i in x.indices) {
            var sum = 0.0f
            for (j in 0 until n) {
                if (i - j >= 0) sum += b[j] * x[i - j]
            }
            for (j in 1 until n) {
                if (i - j >= 0) sum -= a[j] * y[i - j]
            }
            y[i] = sum / a[0]
        }
        return y
    }

    private fun classifyWorkout(data: List<InterpolatedPoint>): String {
        if (tflite == null) return "ERREUR IA NON CHARGÉE"

        if (data.size < WINDOW_SIZE_PTS) {
            val duree = data.size / 50.0f
            return "TROP COURT (${duree}s)"
        }

        val classVotes = FloatArray(EXERCISES.size) { 0f }
        var numWindows = 0

        for (startIdx in 0..(data.size - WINDOW_SIZE_PTS) step STRIDE_PTS) {
            val inputBuffer = Array(1) { Array(WINDOW_SIZE_PTS) { FloatArray(6) } }

            for (i in 0 until WINDOW_SIZE_PTS) {
                val pt = data[startIdx + i]
                inputBuffer[0][i][0] = pt.accX
                inputBuffer[0][i][1] = pt.accY
                inputBuffer[0][i][2] = pt.accZ
                inputBuffer[0][i][3] = pt.gyrX
                inputBuffer[0][i][4] = pt.gyrY
                inputBuffer[0][i][5] = pt.gyrZ
            }

            val outputBuffer = Array(1) { FloatArray(EXERCISES.size) }
            tflite?.run(inputBuffer, outputBuffer)

            val probs = outputBuffer[0]
            for (c in probs.indices) {
                classVotes[c] += probs[c]
            }
            numWindows++
        }

        // Moyenne des probabilités par classe (hors classe repos) avec seuil minimal de 20 %
        var maxAvgProb = -1f
        var bestIndex = 0

        val indexRepos = EXERCISES.indexOfFirst {
            it.equals("Nothing", ignoreCase = true) ||
                    it.equals("Repos", ignoreCase = true) ||
                    it.equals("Null", ignoreCase = true)
        }

        for (c in classVotes.indices) {
            if (c == indexRepos) continue

            val avgProb = classVotes[c] / numWindows
            if (avgProb > maxAvgProb) {
                maxAvgProb = avgProb
                bestIndex = c
            }
        }

        return if (maxAvgProb >= 0.20f) EXERCISES[bestIndex] else "Defaut"
    }


    fun saveToCsv(exerciseName: String, weight: Int, reps: Int, isManual: Boolean) {
        val sdf = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault())
        val dateStr = sdf.format(Date())

        // Format : EXERCICE_YYYYMMDD_HHMMSS_XXKG_YYREPS.csv
        val fileName = "${exerciseName.uppercase()}_${dateStr}_${weight}KG_${reps}REPS.csv"
        val file = File(context.filesDir, fileName)

        try {
            file.bufferedWriter().use { out ->
                out.write("Temps_s,Acc_X,Acc_Y,Acc_Z,Gyr_X,Gyr_Y,Gyr_Z\n")

                if (isManual) {
                    // Ligne neutre pour garantir un CSV non vide côté serveur
                    out.write("0.000,0.0000,0.0000,0.0000,0.0000,0.0000,0.0000\n")
                } else {
                    val data = SessionManager.processedData
                    if (data != null) {
                        for (pt in data) {
                            out.write(String.format(Locale.US, "%.3f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n",
                                pt.timeS, pt.accX, pt.accY, pt.accZ, pt.gyrX, pt.gyrY, pt.gyrZ))
                        }
                    }
                }
            }
            SyncScheduler.enqueue(context)
        } catch (e: Exception) {
            e.printStackTrace()
        }

    }
}