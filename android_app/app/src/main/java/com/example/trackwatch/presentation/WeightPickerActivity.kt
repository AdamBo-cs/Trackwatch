package com.example.trackwatch.presentation

import android.content.Intent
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
import android.view.View
data class ExoConfig(val nom: String, val poidsDefaut: Int, val pas: Int, val isManual: Boolean = false)


class WeightPickerActivity : ComponentActivity() {

    private val exoConfigs = listOf(
        ExoConfig("Defaut", 0, 0),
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

    private var currentExoIndex = 0
    private var currentWeight = 20
    private var currentReps = 10

    private lateinit var tvExo: TextView
    private lateinit var tvPoids: TextView
    private lateinit var tvReps: TextView
    private lateinit var repLayout: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val exerciceDetecte = SessionManager.predictedExercise
        currentExoIndex = exoConfigs.indexOfFirst { it.nom.equals(exerciceDetecte, ignoreCase = true) }
        if (currentExoIndex == -1) currentExoIndex = 0

        currentWeight = exoConfigs[currentExoIndex].poidsDefaut

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            setBackgroundColor(Color.parseColor("#121212"))
            setPadding(5, 10, 5, 10)
        }

        // Sélecteur d'exercice
        val exoLayout = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        }

        val btnPrevExo = Button(this).apply {
            text = "<"
            layoutParams = LinearLayout.LayoutParams(80, 80).apply { setMargins(5, 0, 5, 0) }
            setOnClickListener { changerExercice(-1) }
        }

        tvExo = TextView(this).apply {
            text = exoConfigs[currentExoIndex].nom
            textSize = 14f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.parseColor("#4CAF50"))
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }

        val btnNextExo = Button(this).apply {
            text = ">"
            layoutParams = LinearLayout.LayoutParams(80, 80).apply { setMargins(5, 0, 5, 0) }
            setOnClickListener { changerExercice(1) }
        }

        exoLayout.addView(btnPrevExo)
        exoLayout.addView(tvExo)
        exoLayout.addView(btnNextExo)

        // Sélecteur de poids
        val weightLayout = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        }

        val btnMinusW = Button(this).apply {
            text = "-"
            textSize = 20f
            layoutParams = LinearLayout.LayoutParams(100, 100).apply { setMargins(10, 0, 10, 0) }
            setOnClickListener { modifierPoids(-1) }
        }

        tvPoids = TextView(this).apply {
            text = "$currentWeight kg"
            textSize = 20f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }

        val btnPlusW = Button(this).apply {
            text = "+"
            textSize = 20f
            layoutParams = LinearLayout.LayoutParams(100, 100).apply { setMargins(10, 0, 10, 0) }
            setOnClickListener { modifierPoids(1) }
        }

        weightLayout.addView(btnMinusW)
        weightLayout.addView(tvPoids)
        weightLayout.addView(btnPlusW)

        // Sélecteur de répétitions (affiché uniquement pour les exercices manuels)
        repLayout = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
            visibility = if (exoConfigs[currentExoIndex].isManual) View.VISIBLE else View.GONE
        }

        val btnMinusR = Button(this).apply {
            text = "-"
            textSize = 20f
            layoutParams = LinearLayout.LayoutParams(100, 100).apply { setMargins(10, 0, 10, 0) }
            setOnClickListener { modifierReps(-1) }
        }

        tvReps = TextView(this).apply {
            text = "$currentReps reps"
            textSize = 18f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.parseColor("#3498db"))
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }

        val btnPlusR = Button(this).apply {
            text = "+"
            textSize = 20f
            layoutParams = LinearLayout.LayoutParams(100, 100).apply { setMargins(10, 0, 10, 0) }
            setOnClickListener { modifierReps(1) }
        }

        repLayout.addView(btnMinusR)
        repLayout.addView(tvReps)
        repLayout.addView(btnPlusR)

        val btnSave = Button(this).apply {
            text = "SAUVEGARDER"
            textSize = 12f
            setBackgroundColor(Color.parseColor("#2980b9"))
            setTextColor(Color.WHITE)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply {
                setMargins(20, 5, 20, 5)
            }
        }

        btnSave.setOnClickListener {
            val config = exoConfigs[currentExoIndex]
            val finalExoName = config.nom

            // En mode automatique, 0 indique que les répétitions seront comptées côté serveur
            val repsToSave = if (config.isManual) currentReps else 0

            val processor = SignalProcessor(this)
            processor.saveToCsv(finalExoName, currentWeight, repsToSave, config.isManual)

            Toast.makeText(this, "Sauvegardé.", Toast.LENGTH_SHORT).show()

            SessionManager.clear()
            val intent = Intent(this, MainActivity::class.java)
            intent.flags = Intent.FLAG_ACTIVITY_CLEAR_TOP
            startActivity(intent)
            finish()
        }

        layout.addView(exoLayout)
        layout.addView(weightLayout)
        layout.addView(repLayout)
        layout.addView(btnSave)

        setContentView(layout)
    }

    private fun changerExercice(direction: Int) {
        currentExoIndex += direction

        if (currentExoIndex < 0) currentExoIndex = exoConfigs.size - 1
        if (currentExoIndex >= exoConfigs.size) currentExoIndex = 0

        val config = exoConfigs[currentExoIndex]
        currentWeight = config.poidsDefaut
        currentReps = 10

        tvExo.text = config.nom
        tvPoids.text = "$currentWeight kg"
        tvReps.text = "$currentReps reps"

        repLayout.visibility = if (config.isManual) View.VISIBLE else View.GONE
    }

    private fun modifierPoids(direction: Int) {
        val pas = exoConfigs[currentExoIndex].pas
        currentWeight += (direction * pas)
        if (currentWeight < 0) currentWeight = 0
        tvPoids.text = "$currentWeight kg"
    }

    private fun modifierReps(direction: Int) {
        currentReps += direction
        if (currentReps < 1) currentReps = 1
        tvReps.text = "$currentReps reps"
    }
}