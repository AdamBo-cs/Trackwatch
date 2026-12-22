package com.example.trackwatch.presentation

import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import androidx.activity.ComponentActivity
import com.example.trackwatch.presentation.continuous.ContinuousModeActivity

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.CENTER
        }

        val btnSmart = Button(this).apply { text = "MODE SMART (IA)" }
        val btnContinu = Button(this).apply { text = "MODE CONTINU" }
        val btnLocal = Button(this).apply { text = "MODE BRUT (LOCAL)" }

        layout.addView(btnSmart)
        layout.addView(btnContinu)
        layout.addView(btnLocal)
        setContentView(layout)

        btnSmart.setOnClickListener {
            // Mode SMART : inférence CNN embarquée, lancement direct du décompte
            val intent = Intent(this, DecompteActivity::class.java)
            intent.putExtra("MODE", "SMART")
            intent.putExtra("EXERCICE", "Auto")
            startActivity(intent)
        }

        btnContinu.setOnClickListener {
            // Mode CONTINU : détection automatique des séries sur séance complète
            startActivity(Intent(this, ContinuousModeActivity::class.java))
        }

        btnLocal.setOnClickListener {
            // Mode LOCAL : sélection manuelle de l'exercice et enregistrement CSV brut
            startActivity(Intent(this, MenuLocalActivity::class.java))
        }
    }
}