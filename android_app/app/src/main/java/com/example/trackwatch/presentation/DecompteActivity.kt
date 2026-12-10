package com.example.trackwatch.presentation

import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.os.CountDownTimer
import android.view.Gravity
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import android.view.WindowManager

class DecompteActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        val mode = intent.getStringExtra("MODE") ?: "LOCAL"
        val exercice = intent.getStringExtra("EXERCICE") ?: "Inconnu"

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setBackgroundColor(Color.parseColor("#121212"))
        }

        val tvTitre = TextView(this).apply {
            text = "PRÉPARE-TOI\n$exercice"
            textSize = 14f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setPadding(0, 0, 0, 20)
        }

        val tvChiffre = TextView(this).apply {
            text = "3"
            textSize = 60f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.parseColor("#4CAF50"))
            gravity = Gravity.CENTER
        }

        layout.addView(tvTitre)
        layout.addView(tvChiffre)
        setContentView(layout)

        // Compte à rebours de 3 secondes avant le démarrage de l'enregistrement
        object : CountDownTimer(3000, 1000) {
            override fun onTick(millisUntilFinished: Long) {
                val secondesRestantes = (millisUntilFinished / 1000) + 1
                tvChiffre.text = secondesRestantes.toString()
            }

            override fun onFinish() {
                tvChiffre.text = "GO!"

                val intent = Intent(this@DecompteActivity, EnregistrementActivity::class.java)
                intent.putExtra("MODE", mode)
                intent.putExtra("EXERCICE", exercice)
                startActivity(intent)
                finish()
            }
        }.start()
    }
}