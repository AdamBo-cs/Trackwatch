package com.example.trackwatch.presentation

import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class ProcessingActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            setBackgroundColor(Color.parseColor("#121212"))
        }

        val tvLoading = TextView(this).apply {
            text = "Analyse biomécanique\nen cours..."
            textSize = 14f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
        }

        layout.addView(tvLoading)
        setContentView(layout)

        CoroutineScope(Dispatchers.IO).launch {
            val processor = SignalProcessor(this@ProcessingActivity)
            val success = processor.processWorkout()

            withContext(Dispatchers.Main) {
                if (success) {
                    startActivity(Intent(this@ProcessingActivity, WeightPickerActivity::class.java))
                } else {
                    startActivity(Intent(this@ProcessingActivity, MainActivity::class.java))
                }
                finish()
            }
        }
    }
}