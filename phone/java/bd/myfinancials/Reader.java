package bd.myfinancials;

import android.content.Context;
import android.graphics.*;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.common.MlKit;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.*;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.util.concurrent.TimeUnit;
import org.json.*;

/** Reads the words in a photo on the phone itself, with Google's bundled reader. It has no internet and needs none. */
final class Reader {
    private static TextRecognizer reader;

    /** {"w":..,"h":..,"words":[[text, x, y, width, height, line, confidence], ...]}. Call from a background thread. */
    static synchronized String read(Context c, Bitmap b) throws Exception {
        if (reader == null) {
            try { MlKit.initialize(c.getApplicationContext()); } catch (IllegalStateException e) { /* already started */ }
            reader = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        }
        Text t = Tasks.await(reader.process(InputImage.fromBitmap(b, 0)), 60, TimeUnit.SECONDS);
        JSONArray out = new JSONArray();
        int n = 0;
        for (Text.TextBlock k : t.getTextBlocks()) for (Text.Line l : k.getLines()) {
            for (Text.Element e : l.getElements()) {
                Rect r = e.getBoundingBox();
                if (r != null) out.put(new JSONArray().put(e.getText()).put(r.left).put(r.top).put(r.width()).put(r.height()).put(n).put(Math.round(e.getConfidence() * 100)));
            }
            n++;
        }
        return new JSONObject().put("w", b.getWidth()).put("h", b.getHeight()).put("words", out).toString();
    }
}
