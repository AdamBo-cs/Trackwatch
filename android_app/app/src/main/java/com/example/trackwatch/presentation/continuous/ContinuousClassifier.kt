package com.example.trackwatch.presentation.continuous

import android.content.Context
import org.tensorflow.lite.Interpreter
import java.io.FileInputStream
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel
import kotlin.math.max
import kotlin.math.min

data class RawSample(val timestampMs: Long, val type: Int, val x: Float, val y: Float, val z: Float)

data class InferenceResult(
    val probs: FloatArray,
    val bestExercise: String,
    val bestNonNothingProb: Float,
    val nothingProb: Float
)

/**
 * Exécute le modèle TFLite (modele_trackwatch.tflite) sur une fenêtre de 4 s (200 pts à 50 Hz)
 * pour le mode d'enregistrement continu.
 */
class ContinuousClassifier(context: Context) {

    companion object {
        const val TARGET_FREQUENCY = 50.0f
        const val WINDOW_SIZE_SEC = 4.0f
        const val WINDOW_SIZE_PTS = (WINDOW_SIZE_SEC * TARGET_FREQUENCY).toInt() // 200

        // Laisser à false tant que modele_trackwatch.tflite est entraîné sur données non filtrées
        private const val APPLY_BUTTERWORTH_FILTER = false

        // Ordre strictement identique à classes_map.json
        val EXERCISES = arrayOf(
            "Barbellrow",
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
            "Underhandtricepsextension"
        )
    }

    private var tflite: Interpreter? = null
    private val nothingIndex = EXERCISES.indexOfFirst { it.equals("Nothing", ignoreCase = true) }

    init {
        try {
            tflite = Interpreter(loadModelFile(context, "modele_trackwatch.tflite"))
        } catch (e: Exception) {
            e.printStackTrace()
        }
    }

    private fun loadModelFile(context: Context, modelName: String): MappedByteBuffer {
        val fd = context.assets.openFd(modelName)
        FileInputStream(fd.fileDescriptor).use { fis ->
            return fis.channel.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.declaredLength)
        }
    }

    /** Interpole les dernières 4 s de Acc/Gyr à 50 Hz et renvoie les probabilités du modèle. */
    fun predictWindow(accList: List<RawSample>, gyrList: List<RawSample>): InferenceResult? {
        val interpreter = tflite ?: return null
        if (accList.size < 10 || gyrList.size < 10) return null

        val tStart = max(accList.first().timestampMs, gyrList.first().timestampMs)
        val tEnd = min(accList.last().timestampMs, gyrList.last().timestampMs)
        val windowMs = (WINDOW_SIZE_SEC * 1000.0f).toLong()
        if (tEnd - tStart < windowMs) return null

        val winStart = tEnd - windowMs
        val dtMs = 1000.0f / TARGET_FREQUENCY

        val accX = FloatArray(WINDOW_SIZE_PTS)
        val accY = FloatArray(WINDOW_SIZE_PTS)
        val accZ = FloatArray(WINDOW_SIZE_PTS)
        val gyrX = FloatArray(WINDOW_SIZE_PTS)
        val gyrY = FloatArray(WINDOW_SIZE_PTS)
        val gyrZ = FloatArray(WINDOW_SIZE_PTS)

        for (i in 0 until WINDOW_SIZE_PTS) {
            val tTarget = winStart + (i * dtMs).toLong()
            val a = linearInterp(accList, tTarget)
            val g = linearInterp(gyrList, tTarget)
            accX[i] = a[0]; accY[i] = a[1]; accZ[i] = a[2]
            gyrX[i] = g[0]; gyrY[i] = g[1]; gyrZ[i] = g[2]
        }

        if (APPLY_BUTTERWORTH_FILTER) {
            applyFiltFilt(accX); applyFiltFilt(accY); applyFiltFilt(accZ)
            applyFiltFilt(gyrX); applyFiltFilt(gyrY); applyFiltFilt(gyrZ)
        }

        val input = Array(1) { Array(WINDOW_SIZE_PTS) { FloatArray(6) } }
        for (i in 0 until WINDOW_SIZE_PTS) {
            input[0][i][0] = accX[i]
            input[0][i][1] = accY[i]
            input[0][i][2] = accZ[i]
            input[0][i][3] = gyrX[i]
            input[0][i][4] = gyrY[i]
            input[0][i][5] = gyrZ[i]
        }

        val output = Array(1) { FloatArray(EXERCISES.size) }
        interpreter.run(input, output)
        val probs = output[0]

        var bestIdx = 0
        var bestProb = -1f
        for (c in probs.indices) {
            if (c == nothingIndex) continue
            if (probs[c] > bestProb) {
                bestProb = probs[c]
                bestIdx = c
            }
        }
        val nothingProb = if (nothingIndex >= 0) probs[nothingIndex] else 0f
        return InferenceResult(probs, EXERCISES[bestIdx], bestProb, nothingProb)
    }

    private fun linearInterp(data: List<RawSample>, tTarget: Long): FloatArray {
        if (tTarget <= data.first().timestampMs) return floatArrayOf(data.first().x, data.first().y, data.first().z)
        if (tTarget >= data.last().timestampMs) return floatArrayOf(data.last().x, data.last().y, data.last().z)

        // Recherche binaire pour rester rapide sur des fenêtres de quelques centaines de points
        var lo = 0
        var hi = data.size - 1
        while (hi - lo > 1) {
            val mid = (lo + hi) ushr 1
            if (data[mid].timestampMs <= tTarget) lo = mid else hi = mid
        }
        val p1 = data[lo]
        val p2 = data[hi]
        if (p1.timestampMs == p2.timestampMs) return floatArrayOf(p1.x, p1.y, p1.z)
        val r = (tTarget - p1.timestampMs).toFloat() / (p2.timestampMs - p1.timestampMs).toFloat()
        return floatArrayOf(
            p1.x + r * (p2.x - p1.x),
            p1.y + r * (p2.y - p1.y),
            p1.z + r * (p2.z - p1.z)
        )
    }

    private fun applyFiltFilt(arr: FloatArray) {
        val b = floatArrayOf(0.04658291f, 0.18633162f, 0.27949744f, 0.18633162f, 0.04658291f)
        val a = floatArrayOf(1.0f, -0.7820952f, 0.67997853f, -0.1826757f, 0.03011887f)
        val fwd = lfilter(b, a, arr)
        fwd.reverse()
        val bwd = lfilter(b, a, fwd)
        bwd.reverse()
        for (i in arr.indices) arr[i] = bwd[i]
    }

    private fun lfilter(b: FloatArray, a: FloatArray, x: FloatArray): FloatArray {
        val y = FloatArray(x.size)
        for (i in x.indices) {
            var sum = 0f
            for (j in b.indices) if (i - j >= 0) sum += b[j] * x[i - j]
            for (j in 1 until a.size) if (i - j >= 0) sum -= a[j] * y[i - j]
            y[i] = sum / a[0]
        }
        return y
    }

    fun close() {
        tflite?.close()
        tflite = null
    }
}
