package com.example.trackwatch.presentation.continuous

import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import com.example.trackwatch.presentation.ExercisePresets
import com.example.trackwatch.presentation.sync.SyncScheduler
import java.io.File

/**
 * Écran rapide affiché après le bip de fin de série en mode continu :
 * - Clic direct sur le nom de l'exercice (ou < / >) pour changer l'exercice.
 * - Boutons - / + (au pas classique de l'exercice) pour ajuster le poids.
 * - Bouton VALIDER : renomme le CSV avec <EXO>_<DATE>_<POIDS>KG.csv et lance l'envoi auto.
 */
class ContinuousConfirmActivity : ComponentActivity() {

    companion object {
        const val EXTRA_PENDING_PATH = "extra_pending_path"
        const val EXTRA_PREDICTED_EXO = "extra_predicted_exo"
        const val EXTRA_DATE_STR = "extra_date_str"
    }

    private val exoList = ExercisePresets.CONTINUOUS_LIST
    private var currentExoIdx = 0
    private var currentWeight = 0
    private var pendingPath: String = ""
    private var dateStr: String = ""

    private lateinit var tvExo: TextView
    private lateinit var tvWeight: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        pendingPath = intent.getStringExtra(EXTRA_PENDING_PATH) ?: ""
        val predicted = intent.getStringExtra(EXTRA_PREDICTED_EXO) ?: "Defaut"
        dateStr = intent.getStringExtra(EXTRA_DATE_STR) ?: ""

        currentExoIdx = exoList.indexOfFirst { it.nom.equals(predicted, ignoreCase = true) }
        if (currentExoIdx < 0) currentExoIdx = 0
        currentWeight = ExercisePresets.getLastOrDefaultWeight(this, exoList[currentExoIdx].nom)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setBackgroundColor(Color.parseColor("#111111"))
            setPadding(12, 16, 12, 16)
        }

        val tvHint = TextView(this).apply {
            text = "SÉRIE DÉTECTÉE (clic exo = changer)"
            textSize = 9.5f
            setTextColor(Color.parseColor("#A3A3A3"))
            gravity = Gravity.CENTER
        }

        // Ligne exercice (< | Nom cliquable | >)
        val exoRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        }

        val btnPrev = Button(this).apply {
            text = "<"
            textSize = 14f
            layoutParams = LinearLayout.LayoutParams(68, 68)
            setOnClickListener { changerExercice(-1) }
        }

        tvExo = TextView(this).apply {
            text = exoList[currentExoIdx].nom
            textSize = 14f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.parseColor("#F97316"))
            gravity = Gravity.CENTER
            setPadding(6, 8, 6, 8)
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
            // Clic direct sur l'exercice pour passer au suivant
            setOnClickListener { changerExercice(1) }
        }

        val btnNext = Button(this).apply {
            text = ">"
            textSize = 14f
            layoutParams = LinearLayout.LayoutParams(68, 68)
            setOnClickListener { changerExercice(1) }
        }

        exoRow.addView(btnPrev)
        exoRow.addView(tvExo)
        exoRow.addView(btnNext)

        // Ligne poids (- | XX kg | +)
        val weightRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        }

        val btnMinus = Button(this).apply {
            text = "-"
            textSize = 18f
            layoutParams = LinearLayout.LayoutParams(82, 82)
            setOnClickListener { modifierPoids(-1) }
        }

        tvWeight = TextView(this).apply {
            text = "$currentWeight kg"
            textSize = 19f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }

        val btnPlus = Button(this).apply {
            text = "+"
            textSize = 18f
            layoutParams = LinearLayout.LayoutParams(82, 82)
            setOnClickListener { modifierPoids(1) }
        }

        weightRow.addView(btnMinus)
        weightRow.addView(tvWeight)
        weightRow.addView(btnPlus)

        val btnValidate = Button(this).apply {
            text = "VALIDER"
            textSize = 12f
            setBackgroundColor(Color.parseColor("#22C55E"))
            setTextColor(Color.BLACK)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 0.9f).apply {
                setMargins(16, 6, 16, 4)
            }
            setOnClickListener { validerSerie() }
        }

        root.addView(tvHint)
        root.addView(exoRow)
        root.addView(weightRow)
        root.addView(btnValidate)
        setContentView(root)
    }

    private fun changerExercice(delta: Int) {
        currentExoIdx = (currentExoIdx + delta + exoList.size) % exoList.size
        val cfg = exoList[currentExoIdx]
        currentWeight = ExercisePresets.getLastOrDefaultWeight(this, cfg.nom)
        tvExo.text = cfg.nom
        tvWeight.text = "$currentWeight kg"
    }

    private fun modifierPoids(delta: Int) {
        val pas = maxOf(1, exoList[currentExoIdx].pas)
        currentWeight = maxOf(0, currentWeight + delta * pas)
        tvWeight.text = "$currentWeight kg"
    }

    private fun validerSerie() {
        val cfg = exoList[currentExoIdx]
        ExercisePresets.saveLastWeight(this, cfg.nom, currentWeight)

        val pendingFile = File(pendingPath)
        if (pendingFile.exists()) {
            val outDir = ContinuousSessionService.getOutputDir(this)
            val finalName = "CONTINUOUS_${cfg.nom.uppercase()}_${dateStr}_${currentWeight}KG.csv"
            val finalFile = File(outDir, finalName)
            pendingFile.renameTo(finalFile)
            ContinuousSessionService.markPendingConfirmed(cfg.nom)
            SyncScheduler.enqueue(this)
            Toast.makeText(this, "${cfg.nom} ${currentWeight} kg validé", Toast.LENGTH_SHORT).show()
        }
        finish()
    }
}
