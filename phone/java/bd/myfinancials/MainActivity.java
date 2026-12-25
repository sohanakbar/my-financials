package bd.myfinancials;

import android.Manifest;
import android.app.Activity;
import android.app.KeyguardManager;
import android.content.*;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.*;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.util.AtomicFile;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Pattern;
import org.json.*;

/** Shows the page packed inside the app. It has no internet permission, so nothing here can go online. */
public class MainActivity extends Activity {
    private static final String PAGE = "file:///android_asset/index.html";
    private static final Pattern CODE = Pattern.compile("\\botp\\b|\\betac\\b|verification code|one.?time (pass|pin|code)|security code", Pattern.CASE_INSENSITIVE);
    /** From senders other than the banks, only a text confirming a payment, with an amount, is kept. */
    private static final Pattern AMOUNT = Pattern.compile("(bdt|\\btk\\.?|taka|\u09f3)\\s?[0-9]|[0-9]\\s?(bdt|tk\\b|taka|\u09f3)", Pattern.CASE_INSENSITIVE);
    private static final Pattern PAID = Pattern.compile("(payment|bill|purchase|order|transaction|recharge)\\b.*(success|received|confirmed|completed|\\bpaid\\b)|(received|success|\\bpaid\\b|thank).*(payment|bill|purchase|order|transaction|recharge)\\b", Pattern.CASE_INSENSITIVE | Pattern.DOTALL);
    private static final Pattern NOT_PAID = Pattern.compile("unsuccess|not success|fail|declin|cancel|refund|unpaid|pay now|offer|cash ?back|\\boff\\b|\\bwin\\b|\\bloan\\b|credited", Pattern.CASE_INSENSITIVE);
    /** Words of a bill still to be paid. They only count against a text that doesn't plainly say the payment went through. */
    private static final Pattern NOT_YET = Pattern.compile("\\bdue\\b|overdue|outstanding|reminder|please pay|will be|last date|discount", Pattern.CASE_INSENSITIVE);
    private static final Pattern SURE = Pattern.compile("(payment|bill|purchase|order|transaction|recharge)\\b.{0,200}?\\b(is|was|has been|been)\\s+(success|received|complete|confirmed|paid)", Pattern.CASE_INSENSITIVE | Pattern.DOTALL);
    private static final Pattern MONEY = Pattern.compile("debited|credited|purchase txn|cash wd|withdrawn|paid at|trxid|deposited|transferred", Pattern.CASE_INSENSITIVE);
    private WebView web;
    private View cover;
    private volatile boolean open;
    private boolean asking;
    private long left;
    private boolean away;   // in the camera or photo picker
    private String payment; // the payment the next photo belongs to

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (b != null) payment = b.getString("payment");
        setRecentsScreenshotEnabled(false);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#f0f2f4"));
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#f0f2f4"));
        web.setVisibility(View.INVISIBLE);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setBlockNetworkLoads(true);
        textSize();
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !PAGE.equals(r.getUrl().toString()); }
        });
        web.addJavascriptInterface(new Bridge(), "Phone");
        root.addView(web);
        Button go = new Button(this);
        go.setText("Unlock My Financials");
        go.setAllCaps(false);
        go.setOnClickListener(v -> unlock());
        FrameLayout c = new FrameLayout(this);
        
        c.addView(go, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        cover = c;
        root.addView(cover);
        root.setOnApplyWindowInsetsListener((v, in) -> {
            Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            web.setPadding(0, 0, 0, 0);
            FrameLayout.LayoutParams p = (FrameLayout.LayoutParams) web.getLayoutParams();
            p.setMargins(i.left, i.top, i.right, i.bottom);
            web.setLayoutParams(p);
            return WindowInsets.CONSUMED;
        });
        setContentView(root);
        bars(getPreferences(MODE_PRIVATE).getString("theme", "white"));
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, () -> {
            if (!open) { finish(); return; }
            web.evaluateJavascript("goBack()", r -> { if (!"true".equals(r)) finish(); });
        });
    }

    /** Follows the phone's own text size, as far as the layout holds. */
    private void textSize() { web.getSettings().setTextZoom(Math.round(100 * Math.max(1f, Math.min(1.3f, getResources().getConfiguration().fontScale)))); }

    @Override public void onConfigurationChanged(android.content.res.Configuration c) { super.onConfigurationChanged(c); textSize(); }

    /** The strips above and below the page follow the chosen theme. */
    private void bars(String theme) {
        boolean dark = "dark".equals(theme);
        int bg = Color.parseColor(dark ? "#071624" : "#f0f2f4"), both = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
        ((View) web.getParent()).setBackgroundColor(bg);
        web.setBackgroundColor(bg);
        cover.setBackgroundColor(bg);
        getWindow().getInsetsController().setSystemBarsAppearance(dark ? 0 : both, both);
    }

    @Override protected void onResume() {
        super.onResume();
        if (open && SystemClock.elapsedRealtime() - left > (away ? 300_000 : 60_000)) { open = false; web.setVisibility(View.INVISIBLE); cover.setVisibility(View.VISIBLE); }
        away = false;
        if (!open) unlock(); else web.evaluateJavascript("window.refresh&&refresh()", null);
    }

    @Override protected void onSaveInstanceState(Bundle b) { super.onSaveInstanceState(b); b.putString("payment", payment); }

    /** Photos come back here from the camera (1) or the picker (2). Each is made smaller and kept inside the app. */
    @Override protected void onActivityResult(int code, int result, Intent d) {
        super.onActivityResult(code, result, d);
        String id = payment;
        payment = null;
        java.util.List<Uri> l = new java.util.ArrayList<>();
        if (result == RESULT_OK && id != null) {
            if (code == 1) l.add(Shot.URI);
            else if (d != null && d.getClipData() != null) for (int i = 0; i < d.getClipData().getItemCount() && i < most(id); i++) l.add(d.getClipData().getItemAt(i).getUri());
            else if (d != null && d.getData() != null) l.add(d.getData());
        }
        new Thread(() -> {
            int bad = 0;
            for (Uri u : l) if (!keepPhoto(u, id)) bad++;
            if (code == 1) Shot.file(this).delete();
            if (l.isEmpty()) return;
            String js = "window.photosIn&&photosIn(" + bad + ")";
            runOnUiThread(() -> web.evaluateJavascript(js, null));
        }).start();
    }

    /** Photos picked at once: a pile of receipts, or a few for one payment. */
    private static int most(String id) { return "receipt".equals(id) ? 20 : 6; }

    private File photos() { File f = new File(getFilesDir(), "photos"); f.mkdirs(); return f; }

    private boolean keepPhoto(Uri u, String id) {
        File to = null;
        try {
            Bitmap b = small(u.equals(Shot.URI) ? ImageDecoder.createSource(Shot.file(this)) : ImageDecoder.createSource(getContentResolver(), u), 2200); // enough detail to read small print
            synchronized (MainActivity.class) { long t = System.currentTimeMillis(); do to = new File(photos(), id + "-" + t++ + ".jpg"); while (!to.createNewFile()); }
            try (FileOutputStream o = new FileOutputStream(to)) { if (!b.compress(Bitmap.CompressFormat.JPEG, 85, o)) throw new IOException(); }
            return true;
        } catch (IOException | RuntimeException | OutOfMemoryError e) { if (to != null) to.delete(); return false; }
    }

    private static Bitmap small(ImageDecoder.Source s, int max) throws IOException {
        return ImageDecoder.decodeBitmap(s, (d, info, src) -> {
            int w = info.getSize().getWidth(), h = info.getSize().getHeight(), big = Math.max(w, h);
            d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            if (big > max) d.setTargetSize(Math.max(1, w * max / big), Math.max(1, h * max / big));
        });
    }

    @Override protected void onPause() { super.onPause(); left = SystemClock.elapsedRealtime(); }

    /** The phone's own fingerprint, face or PIN. */
    private void unlock() {
        if (asking || open) return;
        if (!getSystemService(KeyguardManager.class).isDeviceSecure()) { show(); return; }
        asking = true;
        new BiometricPrompt.Builder(this).setTitle("My Financials").setSubtitle("Unlock to see your money")
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG | BiometricManager.Authenticators.DEVICE_CREDENTIAL).build()
            .authenticate(new CancellationSignal(), getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) { asking = false; show(); }
                @Override public void onAuthenticationError(int code, CharSequence m) { asking = false; }
            });
    }

    private void show() {
        open = true;
        left = SystemClock.elapsedRealtime();
        cover.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        if (web.getUrl() == null) web.loadUrl(PAGE); else web.evaluateJavascript("window.refresh&&refresh()", null);
    }

    @Override public void onRequestPermissionsResult(int code, String[] p, int[] r) {
        super.onRequestPermissionsResult(code, p, r);
        if (r.length > 0 && r[0] != PackageManager.PERMISSION_GRANTED && !shouldShowRequestPermissionRationale(Manifest.permission.READ_SMS)) web.evaluateJavascript("denied()", null);
        else web.evaluateJavascript("refresh()", null);
    }

    private static String bank(String from) {
        String f = from == null ? "" : from.toLowerCase(Locale.ROOT);
        return f.startsWith("stanchart") ? "stanchart" : f.matches("ebl\\W*") ? "ebl" : f.matches("bkash\\W*|16247") ? "bkash" : null;
    }

    private class Bridge {
        private AtomicFile file() { return new AtomicFile(new File(getFilesDir(), "mine.json")); }

        /** Bank texts, and other senders' texts only when they confirm a payment. Personal messages, adverts and one-time codes are dropped here and never reach the page. */
        @JavascriptInterface public String texts() {
            if (!open || checkSelfPermission(Manifest.permission.READ_SMS) != PackageManager.PERMISSION_GRANTED) return "";
            JSONArray out = new JSONArray();
            String only = "address LIKE 'stanchart%' OR address LIKE 'ebl%' OR address LIKE 'bkash%' OR address = '16247' OR body LIKE '%payment%' OR body LIKE '%paid%' OR body LIKE '%purchase%' OR body LIKE '%recharge%' OR body LIKE '%transaction%' OR body LIKE '%order%'";
            try (Cursor c = getContentResolver().query(Uri.parse("content://sms/inbox"), new String[]{"address", "date", "body"}, only, null, "date ASC")) {
                while (c != null && c.moveToNext()) {
                    String from = bank(c.getString(0)), body = c.getString(2);
                    if (body == null || CODE.matcher(body).find() && (from == null || !MONEY.matcher(body).find())) continue;
                    JSONObject o = new JSONObject().put("from", from == null ? "other" : from).put("ts", c.getLong(1)).put("body", body);
                    if (from == null) {
                        if (!AMOUNT.matcher(body).find() || !PAID.matcher(body).find() || NOT_PAID.matcher(body).find()
                            || NOT_YET.matcher(body).find() && !SURE.matcher(body).find()) continue;
                        String who = c.getString(0);
                        if (who != null && who.matches(".*[A-Za-z]{3}.*")) o.put("who", who);
                    }
                    out.put(o);
                }
            } catch (JSONException | RuntimeException e) { return "error"; }
            return out.toString();
        }

        private File photo(String name) { return name != null && name.matches("[a-z0-9]+-[0-9]+\\.jpg") ? new File(photos(), name) : null; }

        /** Opens the camera or the phone's photo picker. Neither needs a permission: the app only gets the photos chosen. */
        @JavascriptInterface public void addPhoto(String id, boolean camera) {
            if (!open || id == null || !id.matches("[a-z0-9]+")) return;
            runOnUiThread(() -> {
                Intent i = camera ? new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE).putExtra(android.provider.MediaStore.EXTRA_OUTPUT, Shot.URI)
                        .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    : new Intent(android.provider.MediaStore.ACTION_PICK_IMAGES).setType("image/*").putExtra(android.provider.MediaStore.EXTRA_PICK_IMAGES_MAX, most(id));
                if (camera) i.setClipData(ClipData.newRawUri("", Shot.URI));
                payment = id;
                away = true;
                try { startActivityForResult(i, camera ? 1 : 2); }
                catch (ActivityNotFoundException | SecurityException e) { payment = null; away = false; web.evaluateJavascript("photosIn(1)", null); }
            });
        }

        @JavascriptInterface public String photoNames() {
            String[] l = open ? photos().list() : null;
            return new JSONArray(l == null ? java.util.List.of() : java.util.Arrays.asList(l)).toString();
        }

        /** A photo as text the page can show; size is its longest side. */
        @JavascriptInterface public String photo(String name, int size) {
            File f = photo(name);
            if (!open || f == null || !f.exists()) return "";
            try {
                ByteArrayOutputStream o = new ByteArrayOutputStream();
                small(ImageDecoder.createSource(f), Math.max(50, Math.min(size, 2200))).compress(Bitmap.CompressFormat.JPEG, 85, o);
                return "data:image/jpeg;base64," + android.util.Base64.encodeToString(o.toByteArray(), android.util.Base64.NO_WRAP);
            } catch (IOException | RuntimeException | OutOfMemoryError e) { return ""; }
        }

        @JavascriptInterface public boolean dropPhoto(String name) { File f = photo(name); return open && f != null && f.delete(); }

        /** Gives a receipt's photo to the payment it belongs to. */
        @JavascriptInterface public boolean movePhoto(String name, String id) {
            File f = photo(name);
            if (!open || f == null || !f.exists() || id == null || !id.matches("[a-z0-9]+")) return false;
            File to = new File(photos(), id + name.substring(name.indexOf('-')));
            return !to.exists() && f.renameTo(to);
        }

        /** Reads a photo in the background, then hands the words to the page. */
        @JavascriptInterface public void read(String name) {
            File f = photo(name);
            if (!open || f == null) return;
            new Thread(() -> {
                String s = "";
                try { s = Reader.read(MainActivity.this, small(ImageDecoder.createSource(f), 2200)); } catch (Exception | LinkageError | OutOfMemoryError e) { android.util.Log.w("MyFinancials", "receipt not read: " + e.getClass().getSimpleName()); }
                String js = "window.onRead&&onRead(" + JSONObject.quote(name) + "," + JSONObject.quote(s) + ")";
                runOnUiThread(() -> web.evaluateJavascript(js, null));
            }).start();
        }

        private String cutName = "";
        private Bitmap cutFrom;

        /** One line of a receipt, enlarged, so the owner can say what it is. */
        @JavascriptInterface public String crop(String name, int x, int y, int w, int h) {
            File f = photo(name);
            if (!open || f == null || !f.exists() || w < 1 || h < 1) return "";
            try {
                if (!name.equals(cutName)) { cutFrom = small(ImageDecoder.createSource(f), 2200); cutName = name; }
                int m = Math.max(8, h / 3), l = Math.max(0, x - m), t = Math.max(0, y - m), r = Math.min(cutFrom.getWidth(), x + w + m), b = Math.min(cutFrom.getHeight(), y + h + m);
                if (r <= l || b <= t) return "";
                ByteArrayOutputStream o = new ByteArrayOutputStream();
                Bitmap.createBitmap(cutFrom, l, t, r - l, b - t).compress(Bitmap.CompressFormat.JPEG, 85, o);
                return "data:image/jpeg;base64," + android.util.Base64.encodeToString(o.toByteArray(), android.util.Base64.NO_WRAP);
            } catch (IOException | RuntimeException | OutOfMemoryError e) { return ""; }
        }

        @JavascriptInterface public void bars(String theme) {
            getPreferences(MODE_PRIVATE).edit().putString("theme", theme).apply();
            runOnUiThread(() -> MainActivity.this.bars(theme));
        }

        @JavascriptInterface public void ask() { runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.READ_SMS}, 1)); }

        @JavascriptInterface public void settings() {
            runOnUiThread(() -> startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null))));
        }

        @JavascriptInterface public String load() {
            if (!open) return "";
            if (!file().getBaseFile().exists()) return "{}";
            try { return new String(file().readFully(), StandardCharsets.UTF_8); } catch (IOException e) { return ""; }
        }

        @JavascriptInterface public boolean save(String s) {
            if (!open || s == null) return false;
            AtomicFile f = file();
            FileOutputStream o = null;
            try { o = f.startWrite(); o.write(s.getBytes(StandardCharsets.UTF_8)); f.finishWrite(o); return true; }
            catch (IOException e) { if (o != null) f.failWrite(o); return false; }
        }

        /** Saves the encrypted history in Download, replacing the last file. Returns its name, or nothing if it failed. */
        @JavascriptInterface public String send(String json, String code) {
            if (!open || json == null || code == null || code.length() < 16) return "";
            Uri all = android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, u = null;
            ContentResolver r = getContentResolver();
            String name = "My Financials " + new java.text.SimpleDateFormat("yyyy-MM-dd HHmmss", Locale.ROOT).format(new java.util.Date()) + ".mfp";
            try {
                byte[] data = Pack.seal(json, code);
                ContentValues v = new ContentValues();
                v.put("_display_name", name);
                v.put("mime_type", "application/octet-stream");
                v.put("relative_path", Environment.DIRECTORY_DOWNLOADS);
                u = r.insert(all, v);
                try (OutputStream o = r.openOutputStream(u)) { o.write(data); }
                try { r.delete(all, "_display_name LIKE 'My Financials 20%.mfp' AND _id != ?", new String[]{u.getLastPathSegment()}); } catch (RuntimeException e) { /* an old copy stays; the laptop takes the newest */ }
                return name;
            } catch (Exception | OutOfMemoryError e) {
                if (u != null) try { r.delete(u, null, null); } catch (RuntimeException x) { /* nothing more to do */ }
                return "";
            }
        }

        @JavascriptInterface public void copy(String s) {
            runOnUiThread(() -> getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Bank texts", s)));
        }
    }
}
