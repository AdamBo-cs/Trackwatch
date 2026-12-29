package com.example.trackwatch.presentation.continuous

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import androidx.core.app.NotificationCompat
import com.example.trackwatch.presentation.ExercisePresets
import com.example.trackwatch.presentation.sync.SyncScheduler
import java.io.BufferedWriter
import java.io.File
import java.io.FileWriter
import java.text.SimpleDateFormat
import java.util.ArrayDeque
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors
import kotlin.math.sqrt

data class ContinuousUiState(
    val running: Boolean = false,
    val stateLabel: String = "IDLE",
    val setsSaved: Int = 0,
    val lastExercise: String = "-",
    val lastHeartRate: Int = 0,
    val lastEnergy: Float = 0f
)

/**
 * Service de capture continue (écran éteint autorisé) :
 * - Ring buffer pre-roll de 8 s pour ne pas perdre le début de la 1re répétition.
 * - Déclenchement par énergie/variance (IDLE -> RECORDING).
 * - Inférence TFLite 1 Hz uniquement pendant RECORDING.
 * - Arrêt par hystérésis (Nothing >= 80 % en moyenne sur 10 s ou calme prolongé).
 * - Sauvegarde CSV large (Acc=1, Gyr=4, HR=21) dans filesDir/continuous/.
 */
class ContinuousSessionService : Service(), SensorEventListener {

    enum class CaptureState { IDLE, RECORDING }

    companion object {
        const val ACTION_START = "com.example.trackwatch.continuous.START"
        const val ACTION_STOP = "com.example.trackwatch.continuous.STOP"
        const val SUBDIR_NAME = "continuous"

        private const val CHANNEL_ID = "trackwatch_continuous"
        private const val NOTIF_ID = 1001

        // Paramètres de capture continue
        private const val PREROLL_MS = 8000L
        private const val ENERGY_WINDOW_MS = 1000L
        private const val TICK_INTERVAL_MS = 500L
        private const val INFER_INTERVAL_MS = 1000L

        private const val START_ENERGY_THRESHOLD = 1.6f
        private const val STOP_ENERGY_THRESHOLD = 0.6f
        private const val START_CONSECUTIVE_TICKS = 2      // 1 s active pour déclencher
        private const val STOP_NOTHING_MEAN_THRESHOLD = 0.80f
        private const val STOP_NOTHING_WINDOW = 10         // 10 inférences (~10 s)
        private const val STOP_QUIET_MS = 10000L
        private const val MIN_SET_DURATION_MS = 6000L
        private const val MAX_SET_DURATION_MS = 120000L

        @Volatile
        var uiState = ContinuousUiState()
            private set

        fun getOutputDir(context: Context): File {
            val dir = File(context.filesDir, SUBDIR_NAME)
            if (!dir.exists()) dir.mkdirs()
            return dir
        }

        fun markPendingConfirmed(exerciseName: String) {
            uiState = uiState.copy(
                setsSaved = uiState.setsSaved + 1,
                lastExercise = exerciseName
            )
        }
    }

    private lateinit var sensorManager: SensorManager
    private var accelSensor: Sensor? = null
    private var gyroSensor: Sensor? = null
    private var hrSensor: Sensor? = null
    private var wakeLock: PowerManager.WakeLock? = null

    private var classifier: ContinuousClassifier? = null
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private val handler = Handler(Looper.getMainLooper())

    private val lock = Any()
    private val preRollBuffer = ArrayDeque<RawSample>()
    private val accWindow = ArrayDeque<RawSample>()
    private val gyrWindow = ArrayDeque<RawSample>()

    private var captureState = CaptureState.IDLE
    private var currentWriter: BufferedWriter? = null
    private var currentTempFile: File? = null
    private var setStartMs = 0L
    private var lastActiveMs = 0L
    private var lastInferMs = 0L
    private var highEnergyTicks = 0
    private var lastHrBpm = 0

    private val nothingHistory = ArrayDeque<Float>()
    private val voteSums = FloatArray(ContinuousClassifier.EXERCISES.size)
    private var voteCount = 0

    private val tickRunnable = object : Runnable {
        override fun run() {
            if (!uiState.running) return
            evaluerEtat()
            handler.postDelayed(this, TICK_INTERVAL_MS)
        }
    }

    override fun onCreate() {
        super.onCreate()
        sensorManager = getSystemService(SENSOR_SERVICE) as SensorManager
        accelSensor = sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
        gyroSensor = sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
        hrSensor = sensorManager.getDefaultSensor(Sensor.TYPE_HEART_RATE)
        classifier = ContinuousClassifier(this)
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                stopSession()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_START, null -> {
                if (!uiState.running) startSession()
            }
        }
        return START_STICKY
    }

    private fun startSession() {
        startForeground(NOTIF_ID, buildNotification("Session continue active (en veille)"))
        val pm = getSystemService(POWER_SERVICE) as PowerManager
        wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "TrackWatch:ContinuousLock").apply {
            acquire(2 * 60 * 60 * 1000L) // garde-fou 2 h
        }

        synchronized(lock) {
            preRollBuffer.clear()
            accWindow.clear()
            gyrWindow.clear()
            nothingHistory.clear()
            voteSums.fill(0f)
            voteCount = 0
            captureState = CaptureState.IDLE
            highEnergyTicks = 0
        }

        accelSensor?.let { sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME) }
        gyroSensor?.let { sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME) }
        hrSensor?.let { sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_NORMAL) }

        val existing = getOutputDir(this).listFiles { _, n -> n.endsWith(".csv") && !n.endsWith(".tmp") }?.size ?: 0
        uiState = ContinuousUiState(running = true, stateLabel = "IDLE", setsSaved = existing)
        handler.postDelayed(tickRunnable, TICK_INTERVAL_MS)
    }

    private fun stopSession() {
        handler.removeCallbacks(tickRunnable)
        sensorManager.unregisterListener(this)

        if (captureState == CaptureState.RECORDING) {
            cloreSerie(System.currentTimeMillis())
        }
        finaliserPendingsOrphelins()

        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
        uiState = uiState.copy(running = false, stateLabel = "STOPPED")
    }

    override fun onSensorChanged(event: SensorEvent?) {
        if (event == null) return
        val ts = System.currentTimeMillis()
        val type = event.sensor.type
        val vals = event.values

        if (type == Sensor.TYPE_HEART_RATE) {
            val bpm = vals[0].toInt()
            if (bpm > 0) {
                lastHrBpm = bpm
                uiState = uiState.copy(lastHeartRate = bpm)
                if (captureState == CaptureState.RECORDING) {
                    ecrireLigneAsync("$ts,$type,${vals[0]},0,0\n")
                }
            }
            return
        }

        if (type != Sensor.TYPE_ACCELEROMETER && type != Sensor.TYPE_GYROSCOPE) return

        val sample = RawSample(ts, type, vals[0], vals[1], vals[2])
        synchronized(lock) {
            preRollBuffer.addLast(sample)
            while (preRollBuffer.isNotEmpty() && ts - preRollBuffer.first().timestampMs > PREROLL_MS) {
                preRollBuffer.removeFirst()
            }

            if (type == Sensor.TYPE_ACCELEROMETER) {
                accWindow.addLast(sample)
                while (accWindow.isNotEmpty() && ts - accWindow.first().timestampMs > PREROLL_MS) {
                    accWindow.removeFirst()
                }
            } else {
                gyrWindow.addLast(sample)
                while (gyrWindow.isNotEmpty() && ts - gyrWindow.first().timestampMs > PREROLL_MS) {
                    gyrWindow.removeFirst()
                }
            }
        }

        if (captureState == CaptureState.RECORDING) {
            ecrireLigneAsync("$ts,$type,${vals[0]},${vals[1]},${vals[2]}\n")
        }
    }

    private fun evaluerEtat() {
        val now = System.currentTimeMillis()
        val accCopy: List<RawSample>
        val gyrCopy: List<RawSample>
        synchronized(lock) {
            accCopy = accWindow.toList()
            gyrCopy = gyrWindow.toList()
        }

        val energy = calculerEnergieRecente(accCopy, gyrCopy, now)
        uiState = uiState.copy(lastEnergy = energy, lastHeartRate = lastHrBpm)

        if (captureState == CaptureState.IDLE) {
            if (energy >= START_ENERGY_THRESHOLD) {
                highEnergyTicks++
                if (highEnergyTicks >= START_CONSECUTIVE_TICKS) {
                    demarrerSerie(now)
                }
            } else {
                highEnergyTicks = 0
            }
            return
        }

        // État RECORDING
        if (energy >= STOP_ENERGY_THRESHOLD) {
            lastActiveMs = now
        }

        if (now - lastInferMs >= INFER_INTERVAL_MS) {
            lastInferMs = now
            val res = classifier?.predictWindow(accCopy, gyrCopy)
            if (res != null) {
                nothingHistory.addLast(res.nothingProb)
                while (nothingHistory.size > STOP_NOTHING_WINDOW) nothingHistory.removeFirst()

                for (i in res.probs.indices) voteSums[i] += res.probs[i]
                voteCount++
                if (res.bestNonNothingProb >= 0.20f) {
                    uiState = uiState.copy(lastExercise = res.bestExercise)
                }
            }
        }

        val meanNothing = if (nothingHistory.size >= STOP_NOTHING_WINDOW) {
            nothingHistory.sum() / nothingHistory.size
        } else 0f

        val quietTooLong = (now - lastActiveMs) >= STOP_QUIET_MS
        val nothingTooLong = (nothingHistory.size >= STOP_NOTHING_WINDOW && meanNothing >= STOP_NOTHING_MEAN_THRESHOLD)
        val maxDurationReached = (now - setStartMs) >= MAX_SET_DURATION_MS

        if (quietTooLong || nothingTooLong || maxDurationReached) {
            cloreSerie(now)
        }
    }

    private fun calculerEnergieRecente(acc: List<RawSample>, gyr: List<RawSample>, nowMs: Long): Float {
        val recentAcc = acc.filter { nowMs - it.timestampMs <= ENERGY_WINDOW_MS }
        val recentGyr = gyr.filter { nowMs - it.timestampMs <= ENERGY_WINDOW_MS }
        if (recentAcc.size < 5) return 0f

        val normsAcc = recentAcc.map { sqrt(it.x * it.x + it.y * it.y + it.z * it.z) }
        val meanAcc = normsAcc.average().toFloat()
        val varAcc = normsAcc.map { (it - meanAcc) * (it - meanAcc) }.average().toFloat()

        val meanGyr = if (recentGyr.isNotEmpty()) {
            recentGyr.map { sqrt(it.x * it.x + it.y * it.y + it.z * it.z) }.average().toFloat()
        } else 0f

        return varAcc + meanGyr
    }

    private fun demarrerSerie(nowMs: Long) {
        // Finalise automatiquement toute ancienne série .pending non validée avant d'en démarrer une nouvelle
        finaliserPendingsOrphelins()
        captureState = CaptureState.RECORDING
        setStartMs = nowMs
        lastActiveMs = nowMs
        lastInferMs = 0L
        highEnergyTicks = 0
        nothingHistory.clear()
        voteSums.fill(0f)
        voteCount = 0

        val preRollSnapshot: List<RawSample>
        synchronized(lock) {
            preRollSnapshot = preRollBuffer.toList()
        }

        val outDir = getOutputDir(this)
        val tempFile = File(outDir, "active_$nowMs.csv.tmp")
        currentTempFile = tempFile

        ioExecutor.execute {
            try {
                val writer = BufferedWriter(FileWriter(tempFile, false), 16 * 1024)
                writer.write("Timestamp,SensorType,X,Y,Z\n")
                for (s in preRollSnapshot) {
                    writer.write("${s.timestampMs},${s.type},${s.x},${s.y},${s.z}\n")
                }
                currentWriter = writer
            } catch (e: Exception) {
                e.printStackTrace()
            }
        }

        uiState = uiState.copy(stateLabel = "RECORDING")
        updateNotification("Série en cours d'enregistrement...")
    }

    private fun cloreSerie(nowMs: Long) {
        val duration = nowMs - setStartMs
        val tempFile = currentTempFile
        val writerToClose = currentWriter
        val predictedExo = choisirExerciceFinal()

        captureState = CaptureState.IDLE
        currentWriter = null
        currentTempFile = null

        val isValid = duration >= MIN_SET_DURATION_MS && !predictedExo.equals("Nothing", ignoreCase = true)

        ioExecutor.execute {
            try {
                writerToClose?.flush()
                writerToClose?.close()
            } catch (e: Exception) {
                e.printStackTrace()
            }

            if (tempFile != null && tempFile.exists()) {
                if (isValid) {
                    val sdf = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.getDefault())
                    val dateStr = sdf.format(Date(setStartMs))
                    val pendingFile = File(getOutputDir(this), "PENDING_${predictedExo.uppercase()}_$dateStr.pending")
                    tempFile.renameTo(pendingFile)
                    uiState = uiState.copy(
                        stateLabel = "IDLE",
                        lastExercise = predictedExo
                    )
                    alerterEtOuvrirValidation(pendingFile, predictedExo, dateStr)
                } else {
                    tempFile.delete()
                    uiState = uiState.copy(stateLabel = "IDLE")
                }
            }
        }

        updateNotification("Session continue active (${uiState.setsSaved} séries)")
    }

    private fun alerterEtOuvrirValidation(pendingFile: File, predictedExo: String, dateStr: String) {
        // Double vibration + bip court sur la montre
        try {
            val vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                (getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager).defaultVibrator
            } else {
                @Suppress("DEPRECATION")
                getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vibrator.vibrate(VibrationEffect.createWaveform(longArrayOf(0, 140, 90, 180), -1))
            } else {
                @Suppress("DEPRECATION")
                vibrator.vibrate(250)
            }
        } catch (e: Exception) {
            e.printStackTrace()
        }

        try {
            val tone = ToneGenerator(AudioManager.STREAM_NOTIFICATION, 85)
            tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 220)
            Handler(Looper.getMainLooper()).postDelayed({ tone.release() }, 350L)
        } catch (e: Exception) {
            e.printStackTrace()
        }

        // Ouvre l'écran de validation rapide (exercice + poids)
        val confirmIntent = Intent(this, ContinuousConfirmActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP
            putExtra(ContinuousConfirmActivity.EXTRA_PENDING_PATH, pendingFile.absolutePath)
            putExtra(ContinuousConfirmActivity.EXTRA_PREDICTED_EXO, predictedExo)
            putExtra(ContinuousConfirmActivity.EXTRA_DATE_STR, dateStr)
        }
        startActivity(confirmIntent)
    }

    private fun finaliserPendingsOrphelins() {
        val dir = getOutputDir(this)
        val pendings = dir.listFiles { _, name -> name.endsWith(".pending") } ?: return
        if (pendings.isEmpty()) return
        for (p in pendings) {
            // Format : PENDING_<EXO>_<YYYYMMDD>_<HHMMSS>.pending
            val base = p.name.removePrefix("PENDING_").removeSuffix(".pending")
            val exo = base.substringBefore("_")
            val datePart = base.substringAfter("_", "")
            val poids = ExercisePresets.getLastOrDefaultWeight(this, exo)
            val finalFile = File(dir, "CONTINUOUS_${exo.uppercase()}_${datePart}_${poids}KG.csv")
            p.renameTo(finalFile)
            markPendingConfirmed(exo)
        }
        SyncScheduler.enqueue(this)
    }

    private fun choisirExerciceFinal(): String {
        if (voteCount == 0) return "Defaut"
        val nothingIdx = ContinuousClassifier.EXERCISES.indexOfFirst { it.equals("Nothing", ignoreCase = true) }

        var bestIdx = -1
        var bestAvg = -1f
        for (i in voteSums.indices) {
            if (i == nothingIdx) continue
            val avg = voteSums[i] / voteCount
            if (avg > bestAvg) {
                bestAvg = avg
                bestIdx = i
            }
        }
        return if (bestIdx >= 0 && bestAvg >= 0.20f) ContinuousClassifier.EXERCISES[bestIdx] else "Nothing"
    }

    private fun ecrireLigneAsync(ligne: String) {
        val w = currentWriter ?: return
        ioExecutor.execute {
            try {
                w.write(ligne)
            } catch (e: Exception) {
                e.printStackTrace()
            }
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(
                CHANNEL_ID,
                "TrackWatch Continu",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(ch)
        }
    }

    private fun buildNotification(text: String): Notification {
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("TrackWatch")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true)
            .build()
    }

    private fun updateNotification(text: String) {
        val nm = getSystemService(NotificationManager::class.java)
        nm.notify(NOTIF_ID, buildNotification(text))
    }

    override fun onDestroy() {
        stopSession()
        classifier?.close()
        classifier = null
        ioExecutor.shutdown()
        super.onDestroy()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}
    override fun onBind(intent: Intent?): IBinder? = null
}
