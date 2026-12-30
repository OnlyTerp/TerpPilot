package io.github.gibilator.terppilot

import android.app.Activity
import android.os.Bundle
import android.text.TextPaint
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
        val sample = getString(R.string.sample_words)
        transcript.contentDescription = sample

        fun fit() {
            transcript.text = if (transcript.maxLines == 1) lastWords(sample, transcript.paint, transcript.width) else sample
        }
        fun expand(all: Boolean) {
            transcript.setHorizontallyScrolling(!all)
            transcript.maxLines = if (all) Int.MAX_VALUE else 1
            transcript.ellipsize = if (all) null else TextUtils.TruncateAt.START
            instruction.setText(if (all) R.string.collapse_example else R.string.expand_example)
            fit()
        }
        transcript.addOnLayoutChangeListener { _, left, _, right, _, oldLeft, _, oldRight, _ ->
            if (right - left != oldRight - oldLeft) transcript.post(::fit)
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

    /** The end of the request in whole words. TextView cuts through the middle of one, and still does if a single word is too long. */
    private fun lastWords(text: String, paint: TextPaint, room: Int): String {
        if (paint.measureText(text) <= room) return text
        return text.indices.filter { text[it] == ' ' }.map { "…" + text.substring(it) }.firstOrNull { paint.measureText(it) <= room } ?: text
    }
}
