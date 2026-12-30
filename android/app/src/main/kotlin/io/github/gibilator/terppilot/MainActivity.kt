package io.github.gibilator.terppilot

import android.app.Activity
import android.os.Bundle
import android.text.TextUtils
import android.view.View
import android.widget.TextView

class MainActivity : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        setContentView(R.layout.preview)
        val bar = findViewById<View>(R.id.listening_bar)
        val words = findViewById<View>(R.id.words)
        val transcript = findViewById<TextView>(R.id.transcript)
        val instruction = findViewById<TextView>(R.id.instruction)
        val again = findViewById<View>(R.id.again)
        transcript.setText(R.string.sample_words)

        fun expand(all: Boolean) {
            transcript.setHorizontallyScrolling(!all)
            transcript.maxLines = if (all) Int.MAX_VALUE else 1
            transcript.ellipsize = if (all) null else TextUtils.TruncateAt.START
            instruction.setText(if (all) R.string.collapse_example else R.string.expand_example)
        }
        fun finishExample(message: Int) {
            instruction.setText(message)
            bar.visibility = View.GONE
            again.visibility = View.VISIBLE
        }
        expand(false)
        words.setOnClickListener { expand(transcript.maxLines == 1) }
        findViewById<View>(R.id.cancel).setOnClickListener { finishExample(R.string.cancelled) }
        findViewById<View>(R.id.done).setOnClickListener { finishExample(R.string.finished) }
        again.setOnClickListener {
            expand(false)
            again.visibility = View.GONE
            bar.visibility = View.VISIBLE
        }
    }
}
