package bd.myfinancials;

import android.app.Activity;
import android.graphics.*;
import android.os.Bundle;
import java.io.*;

/** A throwaway app that reads the made-up receipts packed with it and saves what it saw. */
public class Trial extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        new Thread(() -> {
            try {
                for (String n : getAssets().list("trial")) {
                    long t = System.currentTimeMillis();
                    String s;
                    try (InputStream i = getAssets().open("trial/" + n)) { s = Reader.read(this, BitmapFactory.decodeStream(i)); }
                    android.util.Log.i("TRIAL", n + " " + (System.currentTimeMillis() - t) + " ms");
                    try (FileOutputStream o = new FileOutputStream(new File(getExternalFilesDir(null), n + ".json"))) { o.write(s.getBytes("UTF-8")); }
                }
                android.util.Log.i("TRIAL", "DONE");
            } catch (Throwable e) { android.util.Log.e("TRIAL", "FAILED", e); }
        }).start();
    }
}
