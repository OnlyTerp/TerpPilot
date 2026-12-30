package test.crew.speech;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.speech.RecognizerIntent;
import android.widget.Button;
import java.util.ArrayList;
import java.util.Collections;

/** Emulator only. No microphone, network or real speech service. */
public class Words extends Activity {
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Button button = new Button(this);
        button.setText("Return test words");
        button.setAllCaps(false);
        button.setOnClickListener(view -> {
            Intent reply = new Intent().putStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS,
                new ArrayList<>(Collections.singletonList("Use green")));
            setResult(RESULT_OK, reply);
            finish();
        });
        setContentView(button);
    }
}
