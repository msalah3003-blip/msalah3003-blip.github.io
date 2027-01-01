package com.empire.control;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.provider.MediaStore;
import java.io.File;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.content.SharedPreferences;
import android.content.Context;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintManager;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONObject;

/** v2.0: native UI assets (design system, fonts bundled) + live /api/ctl through a cookie-aware bridge. */
public class MainActivity extends Activity {
  static final String REMOTE_DEFAULT = "http://100.80.199.84:8081";
  private WebView ui, login, lockView, gateView, vaultView;
  private VaultBridge vault;
  static volatile VaultBridge VB;   /* 2.6.119: the in-app browser asks it to save a typed password; same single instance */
  private DeviceStore store;
  /* 2.6.129: Gmail OAuth (Authorization Code + PKCE, no client secret). Token lives in its own
     keystore-encrypted file, never in the bundle, never in a log. */
  static final String OAUTH_SCHEME = "com.googleusercontent.apps.925639088358-drrp3853v42p4qij2iamtejk11lhv3fh";
  static final String OAUTH_REDIRECT = OAUTH_SCHEME + ":/oauth2redirect";
  private OAuthStore oauthStore;
  private boolean rebooted = false;
  private TextView banner;
  private TextView forgot;
  private long pausedAt = 0;
  /* 2.10.59: when this process started, so the app can measure its own cold start. */
  static volatile long BOOT0 = 0;
  /* 2.6.29: one unlock covers the app lock and the vault for an hour. */
  static final long UNLOCK_MS = 3600000L;
  long unlockUntil() { try { return prefs == null ? 0 : prefs.getLong("unlock_until", 0); } catch (Throwable t) { return 0; } }
  boolean windowOpen() { return unlockUntil() > System.currentTimeMillis(); }
  void markUnlocked() { try { prefs.edit().putLong("unlock_until", System.currentTimeMillis() + UNLOCK_MS).apply(); } catch (Throwable t) {} }
  void clearWindow() { try { prefs.edit().putLong("unlock_until", 0).apply(); } catch (Throwable t) {} }
  private String lastEntryUrl = "", lastLoginUrl = "";
  private int lastEntryCode = -1, loginBounces = 0;
  private SharedPreferences prefs;
  private String profile = "remote";
  private boolean fellBack = false;
  private long lastLoginLoad = 0;
  private volatile boolean authChecking = false;
  /* 2.11.0: a bubble tap (or the notification) asks for the assistant sheet, not just the app. The ask
     is retried for a few seconds because the page may still be drawing when the intent lands. */
  private boolean wantAsst = false;
  private int asstTries = 0;

  /** v2.2.28: on every return to the foreground the page re-checks for a new build. */
  @Override protected void onResume() {
    super.onResume();
    try {
      if (lockView != null && prefs != null && prefs.getBoolean("lock_on", false)
          && prefs.getString("lock_hash", "").length() > 0 && !windowOpen()) showLock();
    } catch (Throwable t) {}
    try { if (vaultView != null && vaultView.getVisibility() == View.VISIBLE) vaultView.evaluateJavascript("window.__vcheck&&__vcheck()", null); } catch (Throwable t) {}
    if (ui != null) ui.evaluateJavascript("(typeof __resume==='function')?__resume():0", null);
    maybeBioVault();
    try { maybeOpenAsst(); } catch (Throwable t) {}
  }

  /* 2.11.1 (point 22): the app's own login session is written to disk the moment the app leaves the
     foreground, so closing the app does not close the session. */
  @Override protected void onPause() { super.onPause(); pausedAt = System.currentTimeMillis(); try { if (vault != null && !vault.safPending) { vault.onBackground(); if (vaultView != null && vaultView.getVisibility() == View.VISIBLE) vaultView.evaluateJavascript("window.__vwipe&&__vwipe()", null); } } catch (Throwable t) {} try { CookieManager.getInstance().flush(); } catch (Throwable t) {} }

  // ===== v2.5.0: credential vault overlay. Fails closed: leaving the app or the screen wipes the key. =====
  void showVault() {
    runOnUiThread(() -> { try {
      if (vaultView == null) return;
      getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
      vaultView.loadUrl("http://app.local/vault.html");
      vaultView.setVisibility(View.VISIBLE);
      /* 2.6.39: opened from a row while locked, the vault comes up with the fingerprint prompt already
         asking, not with a button he has to find. */
      if (vault != null && vault.bioOpenable()) {
        vaultView.postDelayed(() -> { try { vaultView.evaluateJavascript("try{bioOpen&&bioOpen()}catch(e){}", null); } catch (Throwable t) {} }, 500);
      }
    } catch (Throwable t) {} });
  }
  void hideVault() {
    runOnUiThread(() -> { try {
      if (vaultView != null) { vaultView.setVisibility(View.GONE); vaultView.loadUrl("about:blank"); }
      getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
    } catch (Throwable t) {} });
  }
  private String netPending = null;
  // 2.7.1: <input type=file> and navigator.geolocation were both dead in the WebView — there was no
  // onShowFileChooser and no geolocation prompt, so a camera/GPS request did nothing at all.
  private static final int REQ_PICK = 7301;
  private static final int REQ_CAPTURE = 7302;
  private static final int REQ_GEO = 7303;
  private ValueCallback<Uri[]> pickCallback;
  private Uri captureUri;
  private GeolocationPermissions.Callback geoCb;
  private String geoOrigin;

  @Override public void onRequestPermissionsResult(int req, String[] perms, int[] res) {
    super.onRequestPermissionsResult(req, perms, res);
    if (req == REQ_GEO && geoCb != null) {
      boolean granted = res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED;
      try { geoCb.invoke(geoOrigin, granted, false); } catch (Throwable t) {}
      geoCb = null; geoOrigin = null;
    }
  }

  /** 2.7.1: one chooser for the camera, the photo library and PDFs. Never leaves the callback hanging. */
  private void startPick(boolean capture) {
    try {
      Intent pick = new Intent(Intent.ACTION_GET_CONTENT);
      pick.addCategory(Intent.CATEGORY_OPENABLE);
      pick.setType("*/*");
      pick.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "application/pdf"});
      if (capture) {
        File dir = CapProvider.dir(this);
        File out = new File(dir, "cap_" + System.currentTimeMillis() + ".jpg");
        captureUri = CapProvider.uriFor(out);
        Intent cap = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        cap.putExtra(MediaStore.EXTRA_OUTPUT, captureUri);
        cap.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        Intent chooser = Intent.createChooser(pick, "الرسمة من الكاميرا ولا من الملفات؟");
        chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{cap});
        chooser.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivityForResult(chooser, REQ_PICK);
      } else {
        startActivityForResult(Intent.createChooser(pick, "اختر ملف"), REQ_PICK);
      }
    } catch (Throwable t) {
      pickCallback = null;
      Toast.makeText(this, "تعذر فتح اختيار الملف", Toast.LENGTH_SHORT).show();
    }
  }
  @Override protected void onActivityResult(int req, int res, android.content.Intent data) {
    super.onActivityResult(req, res, data);
    try { if (vault != null) vault.onResult(req, res, data); } catch (Throwable t) {}
    if (req == REQ_PICK) {
      Uri[] out = null;
      if (res == RESULT_OK) {
        if (data != null && data.getClipData() != null) {
          int n = data.getClipData().getItemCount();
          out = new Uri[n];
          for (int i = 0; i < n; i++) out[i] = data.getClipData().getItemAt(i).getUri();
        } else if (data != null && data.getData() != null) {
          out = new Uri[]{data.getData()};
        } else if (captureUri != null && new File(CapProvider.dir(this), captureUri.getLastPathSegment()).length() > 0) {
          out = new Uri[]{captureUri};
        }
      }
      if (pickCallback != null) { pickCallback.onReceiveValue(out); pickCallback = null; }
      captureUri = null;
      return;
    }
    if (req == 7202 && res == RESULT_OK && data != null && data.getData() != null) {
      try {
        java.io.InputStream is = getContentResolver().openInputStream(data.getData());
        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[8192]; int n, tot = 0;
        while ((n = is.read(buf)) > 0) { tot += n; if (tot > 3000000) throw new RuntimeException("big"); bo.write(buf, 0, n); }
        is.close();
        final String js = "window.regImported&&regImported(" + org.json.JSONObject.quote(bo.toString("UTF-8")) + ")";
        if (ui != null) ui.evaluateJavascript(js, null);
      } catch (Throwable t) { Toast.makeText(this, "تعذر قراءة الملف", Toast.LENGTH_LONG).show(); }
    }
    if (req == 7203 && res == RESULT_OK && data != null && data.getData() != null) {
      try {
        java.io.InputStream is = getContentResolver().openInputStream(data.getData());
        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[8192]; int n, tot = 0;
        while ((n = is.read(buf)) > 0) { tot += n; if (tot > 2000000) throw new RuntimeException("big"); bo.write(buf, 0, n); }
        is.close();
        final String js = "window.vzMfGot&&vzMfGot(" + org.json.JSONObject.quote(bo.toString("UTF-8")) + ")";
        if (ui != null) ui.evaluateJavascript(js, null);
      } catch (Throwable t) { Toast.makeText(this, "تعذر قراءة الملف", Toast.LENGTH_LONG).show(); }
    }
    /* 2.6.109: «تصدير قائمة الشبكة»: الملف بيتكتب في المكان اللي هو يختاره على تليفونه، ومفيش شبكة. */
    if (req == 7201) {
      final String blob = netPending; netPending = null;
      try {
        if (res == RESULT_OK && data != null && data.getData() != null && blob != null) {
          try (java.io.OutputStream os = getContentResolver().openOutputStream(data.getData(), "wt")) {
            os.write(blob.getBytes("UTF-8")); os.flush();
          }
          Toast.makeText(this, "اتحفظت قائمة الشبكة", Toast.LENGTH_LONG).show();
        }
      } catch (Throwable t) { Toast.makeText(this, "تعذر حفظ الملف", Toast.LENGTH_LONG).show(); }
    }
  }

  /** 2.3.7: هل هذا الرابط على نفس سيرفر اللوحة؟ ملف التحديث على GitHub Pages ليس كذلك. */
  boolean sameHostAsServer(String url) {
    try {
      String h1 = new java.net.URL(url).getHost();
      String b = base();
      if (h1 == null || b.isEmpty()) return false;
      String h2 = new java.net.URL(b).getHost();
      return h2 != null && h1.equalsIgnoreCase(h2);
    } catch (Throwable t) { return false; }
  }

  String base() {
    String u = prefs.getString("url_" + profile, profile.equals("remote") ? REMOTE_DEFAULT : "");
    if (!u.isEmpty() && !u.startsWith("http")) u = "https://" + u;
    u = u.replaceAll("/+$", "");
    /* 13 Dec (أمان): https بس، أو http على شبكة داخلية (tailnet/لوكال). أي مضيف تاني على http بيترفض
       بدل ما التوكن يمشي في نص مكشوف. الرفض بيدي عنوان فاضي، فالكول بيفشل بدل ما يسرّب. */
    try {
      java.net.URI x = java.net.URI.create(u);
      String sch = x.getScheme() == null ? "" : x.getScheme().toLowerCase();
      String h = x.getHost() == null ? "" : x.getHost();
      if ("https".equals(sch)) return u;
      boolean inner = h.startsWith("100.") || h.startsWith("10.") || h.startsWith("192.168.")
          || "localhost".equals(h) || "127.0.0.1".equals(h);
      if ("http".equals(sch) && inner) return u;
      return "";
    } catch (Throwable t) { return ""; }
  }

  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    BOOT0 = android.os.SystemClock.elapsedRealtime();
    /* 2.11.0 (point 22): a link handed to the app opens in the app's own browser (SiteBrowserActivity),
       never in another app's browser. Same entry the bubble and the device check use. */
    try {
      String ou = getIntent() == null ? null : getIntent().getStringExtra("openUrl");
      if (ou != null && !ou.isEmpty()) {
        Intent sb = new Intent(this, SiteBrowserActivity.class);
        sb.putExtra(SiteBrowserActivity.EX_URL, ou);
        startActivity(sb);
        finish();
        return;
      }
    } catch (Throwable t) {}
    prefs = getSharedPreferences("empire", MODE_PRIVATE);
    try { wantAsst = getIntent() != null && getIntent().getIntExtra("openAs", 0) == 1; } catch (Throwable t) {}
    oauthStore = new OAuthStore(this);
    try { if (getIntent() != null && getIntent().getData() != null
              && String.valueOf(getIntent().getData()).startsWith(OAUTH_SCHEME)) {
            final String u0 = getIntent().getData().toString();
            deliverOauth(u0, 0);
    } } catch (Throwable t) {}
    store = new DeviceStore(this);
    try {
      long bootMs = System.currentTimeMillis() - android.os.SystemClock.elapsedRealtime();
      rebooted = Math.abs(bootMs - prefs.getLong("boot_mark", 0)) > 60000;
      prefs.edit().putLong("boot_mark", bootMs).apply();
    } catch (Throwable t) {}
    profile = prefs.getString("profile", "remote");
    getWindow().setStatusBarColor(Color.parseColor("#0b0f1a"));
    getWindow().setNavigationBarColor(Color.parseColor("#121828"));
    getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    FrameLayout root = new FrameLayout(this);
    root.setBackgroundColor(Color.parseColor("#0b0f1a"));
    ui = new WebView(this); login = new WebView(this);
    for (WebView w : new WebView[]{ui, login}) {
      w.setBackgroundColor(Color.parseColor("#0b0f1a"));
      WebSettings s = w.getSettings();
      s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);
      s.setMediaPlaybackRequiresUserGesture(true);
      if (w == ui) s.setGeolocationEnabled(true);
      s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
      CookieManager.getInstance().setAcceptThirdPartyCookies(w, true);
      root.addView(w, new FrameLayout.LayoutParams(-1, -1));
    }
    CookieManager.getInstance().setAcceptCookie(true);
    banner = new TextView(this);
    banner.setTextColor(Color.WHITE); banner.setTextSize(13); banner.setPadding(24, 16, 24, 16);
    banner.setBackgroundColor(Color.parseColor("#2a3550")); banner.setVisibility(View.GONE);
    root.addView(banner, new FrameLayout.LayoutParams(-1, -2, android.view.Gravity.TOP));
    forgot = new TextView(this);
    forgot.setText("نسيت كلمة المرور");
    forgot.setTextColor(Color.WHITE); forgot.setTextSize(15); forgot.setGravity(android.view.Gravity.CENTER);
    forgot.setBackgroundColor(Color.parseColor("#2a3550")); forgot.setPadding(24, 28, 24, 28); forgot.setVisibility(View.GONE);
    forgot.setOnClickListener(v -> showRecover());
    root.addView(forgot, new FrameLayout.LayoutParams(-1, -2, android.view.Gravity.BOTTOM));
    // v2.3.1: device-code gate. Added before the lock view so the lock always sits on top of it.
    gateView = new WebView(this);
    gateView.setBackgroundColor(Color.parseColor("#0b0f1a"));
    WebSettings gset = gateView.getSettings();
    gset.setJavaScriptEnabled(true); gset.setDomStorageEnabled(true);
    gateView.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
        if (!"app.local".equals(r.getUrl().getHost())) return null;
        String p = r.getUrl().getPath(); if (p == null || p.equals("/")) p = "/enroll.html";
        return assetResp(p);
      }
    });
    gateView.setVisibility(View.GONE);
    root.addView(gateView, new FrameLayout.LayoutParams(-1, -1));
    // v2.5.0: vault overlay. Added before the lock view so the app lock always covers it. Only this view gets the Vault bridge.
    vault = new VaultBridge(this);
    VB = vault;
    vaultView = new WebView(this);
    vaultView.setBackgroundColor(Color.parseColor("#0b0f1a"));
    WebSettings vset = vaultView.getSettings();
    vset.setJavaScriptEnabled(true); vset.setDomStorageEnabled(false);
    vset.setAllowFileAccess(false); vset.setAllowContentAccess(false); vset.setSaveFormData(false);
    vaultView.addJavascriptInterface(vault, "Vault");
    vault.attach(vaultView);
    vaultView.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
        if (!"app.local".equals(r.getUrl().getHost())) return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked", null, new ByteArrayInputStream(new byte[0]));
        String p = r.getUrl().getPath(); if (p == null || p.equals("/")) p = "/vault.html";
        return assetResp(p);
      }
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !"app.local".equals(r.getUrl().getHost()); }
    });
    vaultView.setVisibility(View.GONE);
    root.addView(vaultView, new FrameLayout.LayoutParams(-1, -1));
    // v2.3.0: app lock. A separate WebView on top of everything, so a lock failure can never brick the app.
    lockView = new WebView(this);
    lockView.setBackgroundColor(Color.parseColor("#0b0f1a"));
    WebSettings lset = lockView.getSettings();
    lset.setJavaScriptEnabled(true); lset.setDomStorageEnabled(true);
    // 2.4.1: the bridge was only ever attached to ui, so the lock screen had no Android
    // object at all: it could not read lock state, save a PIN, unlock, or skip.
    lockView.addJavascriptInterface(new Bridge(), "Android");
    lockView.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
        if (!"app.local".equals(r.getUrl().getHost())) return null;
        String p = r.getUrl().getPath(); if (p == null || p.equals("/")) p = "/lock.html";
        return assetResp(p);
      }
    });
    boolean lockOn = prefs.getBoolean("lock_on", false) && prefs.getString("lock_hash", "").length() > 0;
    lockView.setVisibility(lockOn ? View.VISIBLE : View.GONE);
    root.addView(lockView, new FrameLayout.LayoutParams(-1, -1));
    setContentView(root);
    if (lockOn) lockView.loadUrl("http://app.local/lock.html");
    ui.addJavascriptInterface(new Bridge(), "Android");
    ui.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
        String full = r.getUrl().toString(), bs = MainActivity.this.base();
        if (!bs.isEmpty() && full.startsWith(bs + "/api/ctl/videos/") && "GET".equals(r.getMethod())) return proxyMedia(full, r.getRequestHeaders());
        if (!"app.local".equals(r.getUrl().getHost())) return null;
        String p = r.getUrl().getPath(); if (p == null || p.equals("/")) p = "/index.html";
        return assetResp(p);
      }
    });
    ui.setWebChromeClient(new WebChromeClient() {
      @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams params) {
        if (pickCallback != null) { try { pickCallback.onReceiveValue(null); } catch (Throwable t) {} }
        pickCallback = cb;
        boolean capture = params != null && params.isCaptureEnabled();
        startPick(capture);
        return true;
      }
      @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback cb) {
        boolean granted = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
        if (granted) { cb.invoke(origin, true, false); return; }
        geoCb = cb; geoOrigin = origin;
        try {
          requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, REQ_GEO);
        } catch (Throwable t) {
          try { cb.invoke(origin, false, false); } catch (Throwable t2) {}
          geoCb = null; geoOrigin = null;
        }
      }
    });
    login.setWebViewClient(new WebViewClient() {
      @Override public void onPageFinished(WebView v, String u) {
        CookieManager.getInstance().flush();
        if (u == null) return;
        lastLoginUrl = u;
        String path = pathOf(u);
        if (path.startsWith("/dashboard")) { checkAuthThenShow(); return; }
        // v2.3.2: an entry chain that ends anywhere but /login/ or /dashboard/ is a redirect body (nginx's own 302
        // page). Never leave that on screen: bounce back to the login page, and after two bounces say so plainly.
        if (!path.startsWith("/login")) bounceLogin(u);
      }
      @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse e) {
        if (!r.isForMainFrame()) return;
        lastEntryCode = e.getStatusCode();
        deadEnd("السيرفر رد " + e.getStatusCode() + " على صفحة الدخول", r.getUrl().toString(), e.getStatusCode());
      }
      @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
        if (!r.isForMainFrame()) return;
        String d = String.valueOf(e.getDescription());
        if (d != null && d.toUpperCase().contains("REDIRECT")) {
          loginBounces++;
          if (loginBounces <= 2) reloadLogin();
          else deadEnd("السيرفر يعيد التحويل في حلقة", lastLoginUrl, lastEntryCode);
        } else connectFail(d);
      }
    });
    banner.setOnClickListener(v -> { loginBounces = 0; reloadLogin(); });
    try { Notifier.schedule(this); } catch (Throwable t) {}
    startUp();
    try { if (!prefs.getBoolean("lock_on", false)) checkGate(); } catch (Throwable t) {}
    /* 2.11.0 (point 2): the bubble he turned on comes back with the app. It is only started when the
       overlay grant is actually held; without it the service would remove itself anyway. */
    try {
      if (prefs.getBoolean(BubbleService.PREF_ON, false) && BubbleService.canDraw(this)) BubbleService.start(this);
    } catch (Throwable t) {}
  }

  /** One ask, a few tries: the assistant sheet is drawn by the page, and the page may still be loading. */
  void maybeOpenAsst() {
    if (!wantAsst || ui == null) return;
    if (asstTries++ > 8) { wantAsst = false; asstTries = 0; return; }
    try {
      ui.evaluateJavascript("(function(){try{if(typeof openAs==='function'){openAs();return '1';}}catch(e){}return '0';})()",
        v -> {
          if (v != null && v.indexOf('1') >= 0) { wantAsst = false; asstTries = 0; }
          else { try { ui.postDelayed(MainActivity.this::maybeOpenAsst, 700); } catch (Throwable t) {} }
        });
    } catch (Throwable t) { wantAsst = false; asstTries = 0; }
  }

  /** Bundled assets for both WebViews (ui and the lock screen). */
  WebResourceResponse assetResp(String p) {
    try {
      InputStream in = getAssets().open(p.substring(1));
      String mt = p.endsWith(".html") ? "text/html"
        : p.endsWith(".ttf") ? "font/ttf"
        : p.endsWith(".png") ? "image/png"
        : p.endsWith(".js") ? "application/javascript"
        : p.endsWith(".json") ? "application/json"
        : p.endsWith(".webmanifest") ? "application/manifest+json"
        : "application/octet-stream";
      return new WebResourceResponse(mt, "utf-8", in);
    } catch (Exception e) { return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0])); }
  }

  // ===== v2.3.0: app lock (numeric PIN + biometrics). The PIN is stored only as a salted hash on this device. =====
  void showLock() { showLock(false); }

  /** 2.4.1: fail open. A lock with no PIN to check is not a lock, it is a trap, so it never shows. */
  void showLock(boolean allowSetup) {
    runOnUiThread(() -> { try {
      if (lockView == null) return;
      boolean on = prefs.getBoolean("lock_on", false);
      boolean hasPin = prefs.getString("lock_hash", "").length() > 0;
      if (!on || (!hasPin && !allowSetup)) { unlockUi(); return; }
      lockView.loadUrl("http://app.local/lock.html");
      lockView.setVisibility(View.VISIBLE);
    } catch (Throwable t) { unlockUi(); } });
  }

  void unlockUi() {
    markUnlocked();
    runOnUiThread(() -> { try {
      if (lockView != null) lockView.setVisibility(View.GONE);
      if (ui != null) ui.evaluateJavascript("(typeof __onUnlock==='function')?__onUnlock():0", null);
    } catch (Throwable t) {} });
    checkGate();
    maybeBioVault();
  }

  /** The gate turns on only when the server clearly answers the device route with 2xx. Anything else falls back to the password login. */
  void checkGate() {
    new Thread(() -> {
      try {
        String raw = store.read();
        /* 2.6.27: a token that is on disk but could not be decrypted is not the same as no token.
           The old code read the empty string, called it "not enrolled" and showed the enrollment gate,
           which looks exactly like being logged out. */
        if (raw.isEmpty() && store.has() && store.unreadable()) { hideGate(); return; }
        JSONObject saved = raw.isEmpty() ? new JSONObject() : new JSONObject(raw);
        String tok = saved.optString("token", "");
        JSONObject r = httpCall("GET", "/api/ctl/device/state", "", tok);
        int code = r.optInt("code", -1);
        if (code < 200 || code >= 300) { hideGate(); return; }
        boolean enrolled = tok.length() > 0 && saved.optString("device_id", "").length() > 0;
        if (!enrolled || rebooted) showGate(); else hideGate();
      } catch (Throwable t) { hideGate(); }
    }).start();
  }

  void showGate() {
    runOnUiThread(() -> { try { if (gateView == null) return; gateView.loadUrl("http://app.local/enroll.html"); gateView.setVisibility(View.VISIBLE); } catch (Throwable t) {} });
  }

  void hideGate() {
    runOnUiThread(() -> { try { if (gateView != null) gateView.setVisibility(View.GONE); } catch (Throwable t) {} });
  }

  JSONObject httpCall(String method, String path, String body, String token) {
    JSONObject o = new JSONObject();
    try {
      String b = base();
      if (b.isEmpty()) { o.put("code", -1); o.put("body", ""); return o; }
      HttpURLConnection c = (HttpURLConnection) new URL(b + path).openConnection();
      c.setInstanceFollowRedirects(false);
      c.setConnectTimeout(8000); c.setReadTimeout(20000);
      c.setRequestMethod(method);
      String ck = CookieManager.getInstance().getCookie(b);
      if (ck != null) c.setRequestProperty("Cookie", ck);
      if (token != null && !token.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + token);
      c.setRequestProperty("X-Requested-With", "empire-app");
      c.setRequestProperty("Accept", "application/json");
      if (body != null && !body.isEmpty()) {
        c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
        OutputStream os = c.getOutputStream(); os.write(body.getBytes("UTF-8")); os.close();
      }
      int code = c.getResponseCode();
      InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
      String text = "";
      if (in != null) { java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n); text = bo.toString("UTF-8"); }
      c.disconnect();
      o.put("code", code); o.put("body", text);
    } catch (Throwable t) { try { o.put("code", -1); o.put("body", ""); } catch (Throwable t2) {} }
    return o;
  }

  static String first(JSONObject o, String[] keys) {
    for (String k : keys) {
      try { String v = o.optString(k, ""); if (v != null && !v.isEmpty()) return v; } catch (Throwable t) {}
    }
    return "";
  }

  String deviceId() {
    try {
      String id = prefs.getString("device_id", "");
      if (id.isEmpty()) {
        id = java.util.UUID.randomUUID().toString();
        prefs.edit().putString("device_id", id).apply();
      }
      return id;
    } catch (Throwable t) { return ""; }
  }

  static String detailOf(String body, int code) {
    try {
      JSONObject j = new JSONObject(body);
      String d = j.optString("detail", "");
      if (d.isEmpty()) d = j.optString("message", "");
      if (!d.isEmpty()) return d;
    } catch (Throwable t) {}
    return code == 401 ? "الرمز غير صحيح أو انتهت صلاحيته" : (code == 404 ? "المسار غير موجود على السيرفر" : (code < 0 ? "تعذر الوصول للسيرفر" : "HTTP " + code));
  }

  void jsLock(final String s) {
    runOnUiThread(() -> { try {
      if (lockView != null) lockView.evaluateJavascript("window.__bioRes&&__bioRes(" + JSONObject.quote(s) + ")", null);
    } catch (Throwable t) {} });
  }

  private boolean bioLaunchTried = false;

  /**
   * 2.6.0: on opening the app, if the vault can be opened by fingerprint, ask once.
   * Skipped when the app lock is on, because that screen already asks and two prompts in a row is a bug.
   * Cancelling costs nothing: the vault simply stays locked and the vault screen asks again.
   */
  void maybeBioVault() {
    try {
      if (bioLaunchTried || vault == null || !vault.bioOpenable() || windowOpen()) return;
      if (lockView != null && lockView.getVisibility() == View.VISIBLE) return;
      if (prefs.getBoolean("lock_on", false) && prefs.getString("lock_hash", "").length() > 0) return;
      bioLaunchTried = true;
      new android.os.Handler(getMainLooper()).postDelayed(() -> {
        try {
          if (vault == null || !vault.bioOpenable()) return;
          BioVault.unwrap(MainActivity.this, new BioVault.Cb() {
            @Override public void ok(byte[] k) { try { vault.acceptKey(k); } catch (Throwable t) {} }
            @Override public void no(String why) {
              if (why != null && (why.startsWith("stale") || why.startsWith("invalid"))) { try { BioVault.off(MainActivity.this); } catch (Throwable t) {} }
            }
          });
        } catch (Throwable t) {}
      }, 800);
    } catch (Throwable t) {}
  }

  boolean bioAvailable() {
    try {
      if (android.os.Build.VERSION.SDK_INT < 28) return false;
      android.content.pm.PackageManager pm = getPackageManager();
      if (pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_FINGERPRINT)) return true;
      if (android.os.Build.VERSION.SDK_INT >= 29 && pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_FACE)) return true;
      if (android.os.Build.VERSION.SDK_INT >= 29 && pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_IRIS)) return true;
      return false;
    } catch (Throwable t) { return false; }
  }

  static String newSalt() {
    try {
      byte[] b = new byte[16]; new java.security.SecureRandom().nextBytes(b);
      StringBuilder sb = new StringBuilder();
      for (byte x : b) sb.append(String.format("%02x", x));
      return sb.toString();
    } catch (Throwable t) { return ""; }
  }

  static String pinHash(String salt, String pin) {
    try {
      java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
      byte[] d = md.digest((salt + ":" + pin).getBytes("UTF-8"));
      for (int i = 0; i < 20000; i++) d = md.digest(d);
      StringBuilder sb = new StringBuilder();
      for (byte x : d) sb.append(String.format("%02x", x));
      return sb.toString();
    } catch (Throwable t) { return ""; }
  }

  static final long CHUNK = 2L * 1024 * 1024, CAP = 8L * 1024 * 1024;

  static byte[] readAll(InputStream in) throws java.io.IOException {
    java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[16384]; int n;
    while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
    in.close(); return bo.toByteArray();
  }

  WebResourceResponse errResp(int code, String why) {
    return new WebResourceResponse("text/plain", "utf-8", code, why, new java.util.HashMap<String, String>(), new ByteArrayInputStream(new byte[0]));
  }

  /** Media tags cannot send X-Requested-With or reliably carry the session cookie, so fetch natively.
   *  Ranged answers are bounded to ~2 MB chunks, read fully, and re-declared with exact Content-Length and Content-Range so the player never gets an inconsistent response. */
  WebResourceResponse proxyMedia(String url, java.util.Map<String, String> reqH) {
    try {
      String b = base();
      String range = null;
      if (reqH != null) for (java.util.Map.Entry<String, String> e : reqH.entrySet()) if ("range".equalsIgnoreCase(e.getKey())) range = e.getValue();
      String useRange = range;
      if (range != null) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("bytes=(\\d*)-(\\d*)").matcher(range.trim());
        if (m.matches() && !m.group(1).isEmpty()) {
          long st = Long.parseLong(m.group(1)); long lim = st + CHUNK - 1;
          long en = m.group(2).isEmpty() ? lim : Math.min(Long.parseLong(m.group(2)), lim);
          useRange = "bytes=" + st + "-" + en;
        }
      }
      HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
      c.setInstanceFollowRedirects(false);
      c.setConnectTimeout(8000); c.setReadTimeout(30000);
      String ck = CookieManager.getInstance().getCookie(b);
      if (ck != null) c.setRequestProperty("Cookie", ck);
      c.setRequestProperty("X-Requested-With", "empire-app");
      c.setRequestProperty("Accept-Encoding", "identity");
      if (useRange != null) c.setRequestProperty("Range", useRange);
      int code = c.getResponseCode();
      if (code >= 300 && code < 400) { c.disconnect(); return errResp(502, "Bad Gateway"); }
      String ct = c.getContentType(); String mime = ct == null ? "application/octet-stream" : ct.split(";")[0].trim();
      java.util.HashMap<String, String> h = new java.util.HashMap<>();
      h.put("Access-Control-Allow-Origin", "*"); h.put("Accept-Ranges", "bytes");
      if (code >= 400) {
        InputStream ei = c.getErrorStream(); byte[] eb = ei == null ? new byte[0] : readAll(ei);
        h.put("Content-Length", String.valueOf(eb.length));
        return new WebResourceResponse(mime, null, code, "Error", h, new ByteArrayInputStream(eb));
      }
      long declared = c.getContentLengthLong();
      InputStream in = c.getInputStream();
      if (declared > CAP || (declared < 0 && code == 200)) {
        // too large to buffer: pass the stream through as-is
        for (String k : new String[]{"Content-Range", "Content-Length"}) { String v = c.getHeaderField(k); if (v != null) h.put(k, v); }
        return new WebResourceResponse(mime, null, code, code == 206 ? "Partial Content" : "OK", h, in);
      }
      byte[] data = readAll(in); c.disconnect();
      h.put("Content-Length", String.valueOf(data.length));
      if (code == 206) {
        String cr = c.getHeaderField("Content-Range");
        if (cr != null) h.put("Content-Range", cr);
        return new WebResourceResponse(mime, null, 206, "Partial Content", h, new ByteArrayInputStream(data));
      }
      return new WebResourceResponse(mime, null, code, "OK", h, new ByteArrayInputStream(data));
    } catch (Exception e) {
      return errResp(504, "Gateway Timeout");
    }
  }

  void startUp() {
    fellBack = false; forgot.setVisibility(View.GONE);
    ui.loadUrl("http://app.local/index.html");
    ui.setVisibility(View.VISIBLE); login.setVisibility(View.GONE);
  }

  void showUi() {
    runOnUiThread(() -> { banner.setVisibility(View.GONE); login.setVisibility(View.GONE); forgot.setVisibility(View.GONE); ui.setVisibility(View.VISIBLE); ui.evaluateJavascript("window.__authClear&&__authClear();render()", null); });
  }

  /** Confirm the session really works before leaving the login screen; on 401/403 stay put. */
  void checkAuthThenShow() {
    if (authChecking) return;
    authChecking = true;
    new Thread(() -> {
      int code = -1;
      try {
        String b = base();
        HttpURLConnection c = (HttpURLConnection) new URL(b + "/api/ctl/overview").openConnection();
        c.setInstanceFollowRedirects(false);
        c.setConnectTimeout(8000); c.setReadTimeout(8000);
        String ck = CookieManager.getInstance().getCookie(b);
        if (ck != null) c.setRequestProperty("Cookie", ck);
        c.setRequestProperty("X-Requested-With", "empire-app");
        c.setRequestProperty("Accept", "application/json");
        code = c.getResponseCode(); c.disconnect();
      } catch (Exception e) { code = -1; }
      authChecking = false;
      if (code >= 200 && code < 300) { loginBounces = 0; showUi(); return; }
      // Not authenticated. Do not sit on whatever /dashboard/ returned: go back to the login page, twice at most.
      loginBounces++;
      if (loginBounces <= 2) reloadLogin();
      else deadEnd("لم تُفتح جلسة على السيرفر", lastEntryUrl.isEmpty() ? base() + "/login/" : lastEntryUrl, code);
    }).start();
  }

  /** Forgot-password: the app's own page (assets/recover.html), shown instead of the server login page. */
  void showRecover() {
    runOnUiThread(() -> {
      login.setVisibility(View.GONE); forgot.setVisibility(View.GONE); banner.setVisibility(View.GONE);
      ui.loadUrl("http://app.local/recover.html"); ui.setVisibility(View.VISIBLE);
    });
  }

  void showLogin() {
    runOnUiThread(() -> {
      if (base().isEmpty()) { Toast.makeText(this, "Set the server address in Settings", Toast.LENGTH_LONG).show(); return; }
      banner.setText("Sign in to " + profile + " (" + base() + ")"); banner.setVisibility(View.VISIBLE);
      if (login.getVisibility() == View.VISIBLE) return; // already on the login screen: stay, do not reload
      login.setVisibility(View.VISIBLE); forgot.setVisibility(View.VISIBLE); ui.setVisibility(View.GONE);
      long now = System.currentTimeMillis();
      if (now - lastLoginLoad > 1500) { lastLoginLoad = now; login.loadUrl(base() + "/login/?next=/dashboard/app/"); probeEntry(); }
    });
  }

  static String pathOf(String u) {
    try { String p = android.net.Uri.parse(u).getPath(); return p == null ? "" : p; } catch (Throwable t) { return ""; }
  }

  /** Force a fresh load of the login page, even when the login WebView is already visible. */
  void reloadLogin() {
    runOnUiThread(() -> {
      try {
        if (base().isEmpty()) return;
        if (login.getVisibility() != View.VISIBLE) { showLogin(); return; }
        lastLoginLoad = 0;
        banner.setText("Sign in to " + profile + " (" + base() + ")"); banner.setVisibility(View.VISIBLE);
        login.loadUrl(base() + "/login/?next=/dashboard/app/");
        probeEntry();
      } catch (Throwable t) {}
    });
  }

  void bounceLogin(String url) {
    loginBounces++;
    if (loginBounces <= 2) { reloadLogin(); return; }
    deadEnd("انتهى الدخول على صفحة تحويل لا تُعرض", url, lastEntryCode);
  }

  void deadEnd(String why, String url, int code) {
    runOnUiThread(() -> {
      try {
        banner.setText(why + "\nآخر عنوان: " + url + (code > 0 ? "  ·  HTTP " + code : "")
          + "\nاضغط هنا لإعادة المحاولة.");
        banner.setVisibility(View.VISIBLE);
      } catch (Throwable t) {}
    });
  }

  /** v2.3.2: follow the entry chain natively, so the final URL and status are known and an intermediate body is never trusted. */
  void probeEntry() {
    new Thread(() -> {
      String want = base() + "/login/?next=/dashboard/app/";
      String finalUrl = want; int code = -1;
      try {
        HttpURLConnection c = (HttpURLConnection) new URL(want).openConnection();
        c.setInstanceFollowRedirects(true);
        c.setConnectTimeout(8000); c.setReadTimeout(15000);
        c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36");
        code = c.getResponseCode();
        finalUrl = c.getURL().toString();
        c.disconnect();
      } catch (Throwable t) { code = -1; }
      lastEntryUrl = finalUrl; lastEntryCode = code;
      if (code >= 200 && code < 300) return;
      if (code >= 300 && code < 400) deadEnd("السيرفر رد تحويلا لم ينته (3xx)", finalUrl, code);
      else if (code > 0) deadEnd("السيرفر رد " + code + " على صفحة الدخول", finalUrl, code);
    }).start();
  }

  void connectFail(String why) {
    runOnUiThread(() -> {
      String other = profile.equals("remote") ? "local" : "remote";
      String ou = prefs.getString("url_" + other, other.equals("remote") ? REMOTE_DEFAULT : "");
      if (!fellBack && !ou.isEmpty()) {
        fellBack = true; profile = other;
        Toast.makeText(this, "Switching to " + other, Toast.LENGTH_SHORT).show();
        showLogin();
      } else {
        banner.setText("Cannot reach server: " + why + "\nTried: " + base() + " (" + profile + ")\nCheck Tailscale / the address in Settings, then reopen."); banner.setVisibility(View.VISIBLE);
      }
    });
  }

  /* 2.6.129: the consent screen returns here through the custom scheme. Hand the raw redirect to the
     page; the page checks the state value and only then asks for a token. */
  void deliverOauth(final String url, final int attempt) {
    runOnUiThread(() -> {
      try {
        if (ui == null) { if (attempt < 5) ui.postDelayed(() -> deliverOauth(url, attempt + 1), 700); return; }
        ui.evaluateJavascript("window.__oauth&&__oauth(" + JSONObject.quote(url) + ")", null);
      } catch (Throwable t) {
        if (attempt < 5) { try { ui.postDelayed(() -> deliverOauth(url, attempt + 1), 700); } catch (Throwable t2) {} }
      }
    });
  }
  @Override protected void onNewIntent(android.content.Intent intent) {
    super.onNewIntent(intent);
    try {
      setIntent(intent);
      if (intent != null && intent.getData() != null && String.valueOf(intent.getData()).startsWith(OAUTH_SCHEME)) {
        deliverOauth(intent.getData().toString(), 0);
      }
      /* 2.11.0: a second bubble tap while the app is already open still opens the assistant sheet. */
      if (intent != null && intent.getIntExtra("openAs", 0) == 1) { wantAsst = true; asstTries = 0; maybeOpenAsst(); }
    } catch (Throwable t) {}
  }

  class Bridge {
    @JavascriptInterface public void openApprovals() { runOnUiThread(() -> {
      if (ui == null || ui.getVisibility() != View.VISIBLE || !"http://app.local/index.html".equals(ui.getUrl())) return;
      if (lockView != null && lockView.getVisibility() == View.VISIBLE) return;
      startActivity(new Intent(MainActivity.this, ApprovalActivity.class));
    }); }

    @JavascriptInterface public void openVault() { MainActivity.this.showVault(); }

    /* 2.11.0 (point 2): the bubble, from the app's own side. bubbleState answers what is true now -
       "on" only when the service is up and drawing, "perm" when the overlay grant is missing, "off"
       otherwise - so a screen can never show "شغالة" because a button was pressed. */
    @JavascriptInterface public String bubbleState() {
      try {
        if (!BubbleService.canDraw(MainActivity.this)) return "perm";
        return BubbleService.live() ? "on" : "off";
      } catch (Throwable t) { return "off"; }
    }
    @JavascriptInterface public String bubbleOn() {
      try {
        if (!BubbleService.canDraw(MainActivity.this)) {
          startActivity(new android.content.Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
              android.net.Uri.parse("package:" + getPackageName())));
          return "perm";
        }
        prefs.edit().putBoolean(BubbleService.PREF_ON, true).apply();
        BubbleService.start(MainActivity.this);
        return BubbleService.live() ? "on" : "starting";
      } catch (Throwable t) { return "err"; }
    }
    @JavascriptInterface public String bubbleOff() {
      try {
        prefs.edit().putBoolean(BubbleService.PREF_ON, false).apply();
        BubbleService.stop(MainActivity.this);
        return "off";
      } catch (Throwable t) { return "err"; }
    }
    /* 2.6.37: the account row's one tap. MainActivity holds the single VaultBridge instance; it
       answers ok / locked / nomatch / err and never a secret. */
    /* 2.6.39: is the vault locked right now - so the register can say so before he taps. */
    @JavascriptInterface public String vaultLocked() {
      try { return (vault == null || !vault.isUnlocked()) ? "1" : "0"; } catch (Throwable t) { return "1"; }
    }
    /* 2.6.105: the accounts screen asks whether the vault has an entry for a host (1/0/L) and opens it.
       Neither call returns a secret. */
    /* 2.6.179: «استيراد مانيفست الأسماء»: بيفتح ملف JSON من تليفونه وبيبعت نصه للشاشة.
       الشاشة هي اللي بتفحصه (أسماء ومواقع بس) وتحفظه على التليفون؛ مفيش قيمة سرية بتخرج من الجهاز. */
    @JavascriptInterface public String importManifest() {
      try {
        runOnUiThread(() -> { try {
          android.content.Intent it = new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT);
          it.addCategory(android.content.Intent.CATEGORY_OPENABLE);
          it.setType("*/*");
          startActivityForResult(it, 7203);
        } catch (Throwable t) { Toast.makeText(MainActivity.this, "تعذر فتح اختيار الملف", Toast.LENGTH_LONG).show(); } });
        return "ok";
      } catch (Throwable t) { return "err:fail"; }
    }
    @JavascriptInterface public String importReg() {
      try {
        runOnUiThread(() -> { try {
          android.content.Intent it = new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT);
          it.addCategory(android.content.Intent.CATEGORY_OPENABLE);
          it.setType("*/*");
          startActivityForResult(it, 7202);
        } catch (Throwable t) { Toast.makeText(MainActivity.this, "تعذر فتح اختيار الملف", Toast.LENGTH_LONG).show(); } });
        return "ok";
      } catch (Throwable t) { return "err:fail"; }
    }
    @JavascriptInterface public String exportNet(final String json) {
      try {
        if (json == null || json.length() < 2 || json.length() > 2000000) return "err:size";
        netPending = json;
        runOnUiThread(() -> { try {
          android.content.Intent it = new android.content.Intent(android.content.Intent.ACTION_CREATE_DOCUMENT);
          it.addCategory(android.content.Intent.CATEGORY_OPENABLE);
          it.setType("application/json");
          it.putExtra(android.content.Intent.EXTRA_TITLE, "network-list-" + new java.text.SimpleDateFormat("yyyyMMdd-HHmm", java.util.Locale.US).format(new java.util.Date()) + ".json");
          startActivityForResult(it, 7201);
        } catch (Throwable t) { netPending = null; Toast.makeText(MainActivity.this, "تعذر فتح اختيار الملف", Toast.LENGTH_LONG).show(); } });
        return "ok";
      } catch (Throwable t) { return "err:fail"; }
    }
    @JavascriptInterface public String vaultHasHost(String host) {
      try { return vault == null ? "L" : vault.hasHost(host); } catch (Throwable t) { return ""; }
    }
    @JavascriptInterface public String vaultOpenHost(String host, String url) {
      try { return vault == null ? "locked" : vault.openForHost(host); } catch (Throwable t) { return "err"; }
    }
    @JavascriptInterface public String copyForHost(String host, String url) {
      try { return vault == null ? "err" : vault.copyForHost(host, url); } catch (Throwable t) { return "err"; }
    }

    @JavascriptInterface public String base() { return MainActivity.this.base(); }
    @JavascriptInterface public String appVer() {
      try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception e) { return ""; }
    }
    /* 2.10.59: the page reports the moment its first screen was on the glass; this returns the whole
       cold start (process start -> first screen) and keeps it for the diagnostics panel. */
    @JavascriptInterface public long boot(long pageMs) {
      try {
        long ms = android.os.SystemClock.elapsedRealtime() - BOOT0;
        prefs.edit().putLong("boot_ms", ms).putLong("boot_page", pageMs)
             .putLong("boot_at", System.currentTimeMillis()).apply();
        return ms;
      } catch (Throwable t) { return -1; }
    }
    @JavascriptInterface public String bootMs() {
      try { return prefs.getLong("boot_ms", -1) + "|" + prefs.getLong("boot_at", 0); } catch (Throwable t) { return "-1|0"; }
    }
    @JavascriptInterface public int appCode() {
      try { android.content.pm.PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
        return android.os.Build.VERSION.SDK_INT >= 28 ? (int) pi.getLongVersionCode() : pi.versionCode; } catch (Throwable e) { return 0; }
    }
    @JavascriptInterface public String getCfg() {
      try { JSONObject o = new JSONObject();
        o.put("profile", profile);
        o.put("remote", prefs.getString("url_remote", REMOTE_DEFAULT));
        o.put("local", prefs.getString("url_local", ""));
        o.put("unlockUntil", prefs.getLong("unlock_until", 0));
        return o.toString(); } catch (Exception e) { return "{}"; }
    }
    @JavascriptInterface public void setCfg(String p, String r, String l) {
      prefs.edit().putString("profile", p).putString("url_remote", r).putString("url_local", l).apply();
      profile = p;
    }

    // v2.2.25: every link opens as a Chrome Custom Tab. Sessions and saved passwords stay in the
    // browser; the app never sees a credential and stores none.
    /* 2.6.18: يفتح رابطا خارجيا ويعيد هل وجد تطبيقا يفتحه، حتى تقول الشاشة «تعذر الفتح» بدل الفشل الصامت. */
    @JavascriptInterface public boolean openExt(final String url) {
      try {
        android.net.Uri u = android.net.Uri.parse(url);
        android.content.Intent i = new android.content.Intent(android.content.Intent.ACTION_VIEW, u);
        i.addCategory(android.content.Intent.CATEGORY_BROWSABLE);
        i.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
        if (getPackageManager().resolveActivity(i, 0) == null) {
          runOnUiThread(() -> Toast.makeText(MainActivity.this, "لا يوجد تطبيق يفتح هذا الرابط", Toast.LENGTH_LONG).show());
          return false;
        }
        startActivity(i);
        return true;
      } catch (Exception e) {
        runOnUiThread(() -> Toast.makeText(MainActivity.this, "لا يوجد تطبيق يفتح هذا الرابط", Toast.LENGTH_LONG).show());
        return false;
      }
    }
    /* 2.6.63 مواقعي: يفتح أحد مواقعه داخل متصفح التطبيق نفسه، بلا خزنة وبلا اعتماد.
       الصفحة تُحمّل كما هي، والجلسة (الكوكيز) تبقى في WebView بعد إغلاق التطبيق.
       مواقع جوجل وفيسبوك لا تقبل الدخول داخل WebView، فتُسلَّم للمتصفح ويُبلَّغ بذلك. */
    /* 2.6.119: the sign-in log (time, host, entry name, result). No secret is ever in it. */
    @JavascriptInterface public String loginLog() { return LoginLog.read(MainActivity.this); }
    @JavascriptInterface public void clearLoginLog() { LoginLog.clear(MainActivity.this); }
    /* 2.11.1 (point 22): EVERY site link lands in the app's one persistent site browser, Google and
       Facebook included. Those two refuse to sign in inside an app's WebView, and until now that was
       answered by handing the link to another app's browser on its own - which is the handoff point 22
       asked to stop. The answer now is a «متصفح» button in the browser's own bar, pressed by him, so
       the page is still reachable and nothing leaves the app by itself. */
    @JavascriptInterface public String openSite(final String url) {
      try {
        String u = url == null ? "" : url.trim();
        if (u.isEmpty()) return "nourl";
        if (!u.matches("(?i)^https?://.*")) u = "https://" + u;
        final String furl = u;
        runOnUiThread(() -> { try { SiteBrowserActivity.open(MainActivity.this, furl); } catch (Throwable t) { openExt(furl); } });
        return "ok";
      } catch (Throwable t) { return "err:fail"; }
    }
    @JavascriptInterface public void open(final String url) { openTab(url); }
    /* 2.11.0 (point 22): this used to hand every site link to a Chrome Custom Tab, so the app had no
       session with his sites and each tap started signed out. A web link now opens in the app's own
       site browser, which keeps the cookie jar and the history. Only a non-web scheme (tel:, mailto:,
       intent:) still leaves the app, because nothing in here can handle it. */
    @JavascriptInterface public void openTab(final String url) {
      runOnUiThread(() -> { try {
        String u = url == null ? "" : url.trim();
        if (u.isEmpty()) return;
        if (!u.matches("(?i)^https?://.*")) { openExt(u); return; }
        android.content.Intent i = new android.content.Intent(MainActivity.this, SiteBrowserActivity.class);
        i.putExtra(SiteBrowserActivity.EX_URL, u);
        startActivity(i);
      } catch (Exception e) { Toast.makeText(MainActivity.this, "cannot open", Toast.LENGTH_SHORT).show(); } });
    }
    void jsUpd(final String state, final String extra) {
      runOnUiThread(() -> { try { ui.evaluateJavascript("window.__updRes&&__updRes(" + JSONObject.quote(state) + "," + JSONObject.quote(extra == null ? "" : extra) + ")", null); } catch (Throwable t) {} });
    }

    static String sha256Of(java.io.File f) {
      try {
        java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
        java.io.FileInputStream in = new java.io.FileInputStream(f);
        byte[] buf = new byte[16384]; int n;
        while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        in.close();
        StringBuilder sb = new StringBuilder();
        for (byte b : md.digest()) sb.append(String.format("%02x", b));
        return sb.toString();
      } catch (Exception e) { return ""; }
    }

    void installApk(final java.io.File apk) {
      try {
        if (android.os.Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
          jsUpd("perm", "");
          try {
            android.content.Intent st = new android.content.Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, android.net.Uri.parse("package:" + getPackageName()));
            st.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(st);
          } catch (Exception e2) {}
          return;
        }
        android.content.Intent i = new android.content.Intent(android.content.Intent.ACTION_VIEW);
        i.setDataAndType(ApkProvider.uriFor(apk), "application/vnd.android.package-archive");
        i.addFlags(android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivity(i);
        jsUpd("install", "");
      } catch (Exception e) { jsUpd("bad", String.valueOf(e.getMessage())); }
    }

    /** v2.2.29: download the new APK, verify its sha256, then hand it to the system installer. */
    @JavascriptInterface public void updateApk(final String json) {
      new Thread(() -> {
        String url = "", sha = "", ver = "";
        try { JSONObject o = new JSONObject(json);
          url = o.optString("url", ""); sha = o.optString("sha256", "").trim().toLowerCase(); ver = o.optString("version", "");
        } catch (Exception e) { jsUpd("bad", "bad request"); return; }
        if (url.isEmpty()) { jsUpd("bad", "no url"); return; }
        if (sha.length() != 64) { jsUpd("nohash", ""); return; }
        if (!url.startsWith("http")) url = base() + url;
        java.io.File dir = new java.io.File(getCacheDir(), "apk"); dir.mkdirs();
        java.io.File out = new java.io.File(dir, "empire-" + (ver.isEmpty() ? "update" : ver.replaceAll("[^0-9A-Za-z._-]", "_")) + ".apk");
        if (out.exists() && sha.equals(sha256Of(out))) { runOnUiThread(() -> installApk(out)); return; }
        HttpURLConnection c = null;
        try {
          jsUpd("downloading", "");
          c = (HttpURLConnection) new URL(url).openConnection();
          c.setInstanceFollowRedirects(true); c.setConnectTimeout(10000); c.setReadTimeout(30000);
          if (MainActivity.this.sameHostAsServer(url)) {
            String ck = CookieManager.getInstance().getCookie(base());
            if (ck != null) c.setRequestProperty("Cookie", ck);
          }
          c.setRequestProperty("X-Requested-With", "empire-app");
          int code = c.getResponseCode();
          if (code < 200 || code >= 300) { jsUpd("http", String.valueOf(code)); return; }
          java.io.InputStream in = c.getInputStream();
          java.io.FileOutputStream fo = new java.io.FileOutputStream(out);
          byte[] buf = new byte[16384]; int n;
          while ((n = in.read(buf)) > 0) fo.write(buf, 0, n);
          fo.close(); in.close();
          String got = sha256Of(out);
          if (!got.equals(sha)) { out.delete(); jsUpd("mismatch", got); return; }
          final java.io.File apk = out;
          runOnUiThread(() -> installApk(apk));
        } catch (Exception e) {
          out.delete();
          jsUpd("net", "");
        } finally { if (c != null) c.disconnect(); }
      }).start();
    }

    @JavascriptInterface public void copy(final String t) {
      runOnUiThread(() -> { android.content.ClipboardManager cm = (android.content.ClipboardManager) getSystemService(CLIPBOARD_SERVICE); cm.setPrimaryClip(android.content.ClipData.newPlainText("t", t)); });
    }
    @JavascriptInterface public void download(final String path, final String name) {
      runOnUiThread(() -> { try {
        String b = MainActivity.this.base();
        android.app.DownloadManager.Request r = new android.app.DownloadManager.Request(android.net.Uri.parse(b + path));
        String ck = CookieManager.getInstance().getCookie(b);
        if (ck != null) r.addRequestHeader("Cookie", ck);
        r.addRequestHeader("X-Requested-With", "empire-app");
        r.setTitle(name); r.setNotificationVisibility(android.app.DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
        r.setDestinationInExternalPublicDir(android.os.Environment.DIRECTORY_DOWNLOADS, name);
        ((android.app.DownloadManager) getSystemService(DOWNLOAD_SERVICE)).enqueue(r);
        Toast.makeText(MainActivity.this, "Downloading " + name, Toast.LENGTH_SHORT).show();
      } catch (Exception e) { Toast.makeText(MainActivity.this, "download failed", Toast.LENGTH_SHORT).show(); } });
    }
    // 2.6.276: hand a generated HTML document to the system print dialog (Save as PDF).
    // It prints an offscreen WebView, not the app screen, so the PDF is only the BOQ.
    @JavascriptInterface public void printHtml(final String jobName, final String html) {
      runOnUiThread(new Runnable() { public void run() {
        try {
          final WebView wv = new WebView(MainActivity.this);
          wv.getSettings().setJavaScriptEnabled(false);
          wv.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView view, String url) {
              try {
                PrintManager pm = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                PrintDocumentAdapter ad = view.createPrintDocumentAdapter(jobName);
                pm.print(jobName, ad, new PrintAttributes.Builder()
                    .setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
              } catch (Throwable t) {
                Toast.makeText(MainActivity.this, "فشل أمر الطباعة: " + t, Toast.LENGTH_LONG).show();
              }
            }
          });
          wv.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
        } catch (Throwable t) {
          Toast.makeText(MainActivity.this, "فشل أمر الطباعة: " + t, Toast.LENGTH_LONG).show();
        }
      }});
    }
    // 2.6.271: write a text file the app generated (CSV/BOQ) into Downloads.
    // API 29+ goes through MediaStore, older builds fall back to the app's external files dir.
    @JavascriptInterface public String saveText(final String name, final String mime, final String text) {
      try {
        if (android.os.Build.VERSION.SDK_INT >= 29) {
          android.content.ContentValues v = new android.content.ContentValues();
          v.put(android.provider.MediaStore.Downloads.DISPLAY_NAME, name);
          v.put(android.provider.MediaStore.Downloads.MIME_TYPE, mime);
          v.put(android.provider.MediaStore.Downloads.RELATIVE_PATH, android.os.Environment.DIRECTORY_DOWNLOADS);
          android.net.Uri u = getContentResolver().insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
          if (u == null) return "err:insert";
          java.io.OutputStream os = getContentResolver().openOutputStream(u);
          if (os == null) return "err:stream";
          os.write(text.getBytes("UTF-8")); os.flush(); os.close();
          return "ok:Downloads/" + name;
        }
        java.io.File f = new java.io.File(getExternalFilesDir(null), name);
        java.io.FileOutputStream fo = new java.io.FileOutputStream(f);
        fo.write(text.getBytes("UTF-8")); fo.flush(); fo.close();
        return "ok:" + f.getAbsolutePath();
      } catch (Throwable t) { return "err:" + t.getMessage(); }
    }
    @JavascriptInterface public void ping(final int id, final String url) {
      new Thread(() -> {
        int code = -1; long t0 = System.currentTimeMillis();
        try { HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection(); c.setConnectTimeout(6000); c.setReadTimeout(6000); c.setInstanceFollowRedirects(true); c.setRequestProperty("User-Agent", "Mozilla/5.0"); code = c.getResponseCode(); c.disconnect(); } catch (Exception e) { code = -1; }
        final String r = "{\"code\":" + code + ",\"ms\":" + (System.currentTimeMillis() - t0) + "}"; final int fc = code == -1 ? 0 : 200;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(r) + ")", null));
      }).start();
    }
    @JavascriptInterface public boolean notifOk() { return android.os.Build.VERSION.SDK_INT < 33 || checkSelfPermission("android.permission.POST_NOTIFICATIONS") == android.content.pm.PackageManager.PERMISSION_GRANTED; }
    @JavascriptInterface public void askNotif() { runOnUiThread(() -> { if (android.os.Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 11); }); }
    @JavascriptInterface public void setNotify(String json) {
      try { JSONObject o = new JSONObject(json); SharedPreferences.Editor e = prefs.edit();
        for (String k : new String[]{"nf_on","nf_done","nf_fail","nf_comment","nf_digest"}) if (o.has(k)) e.putBoolean(k, o.getBoolean(k));
        e.apply(); } catch (Exception ex) {}
    }
    @JavascriptInterface public String getNotify() {
      try { JSONObject o = new JSONObject(); for (String k : new String[]{"nf_on","nf_done","nf_fail","nf_comment","nf_digest"}) o.put(k, prefs.getBoolean(k, true)); return o.toString(); } catch (Exception e) { return "{}"; }
    }
    @JavascriptInterface public void pollNow() { new Thread(() -> { try { Notifier.check(MainActivity.this, false); } catch (Throwable t) {} }).start(); }
    @JavascriptInterface public void testNotify() { new Thread(() -> { try { Notifier.check(MainActivity.this, true); } catch (Throwable t) {} }).start(); }
    // ===== v2.3.0: app lock bridge. Never exposes a stored PIN, only yes/no answers. =====
    @JavascriptInterface public String lockState() {
      try {
        JSONObject o = new JSONObject();
        o.put("on", prefs.getBoolean("lock_on", false));
        o.put("hasPin", prefs.getString("lock_hash", "").length() > 0);
        o.put("len", prefs.getInt("lock_len", 0));
        o.put("bio", bioAvailable());
        o.put("bioOn", prefs.getBoolean("bio_on", true));
        o.put("until", prefs.getLong("unlock_until", 0));
        return o.toString();
      } catch (Throwable t) { return "{}"; }
    }

    @JavascriptInterface public String setPin(String pin) {
      try {
        if (pin == null || !pin.matches("\\d{6,8}")) return "bad";
        String salt = newSalt(); if (salt.isEmpty()) return "err";
        String h = pinHash(salt, pin); if (h.isEmpty()) return "err";
        prefs.edit().putString("lock_salt", salt).putString("lock_hash", h).putInt("lock_len", pin.length()).putBoolean("lock_on", true).apply();
        return "ok";
      } catch (Throwable t) { return "err"; }
    }

    /* 13 Dec: توكن الشات لكل جهاز. الـWorker بيرفض /chat و/sig من غيره. */
    @JavascriptInterface public String chatToken() {
      try { return prefs.getString("chat_tok", ""); } catch (Throwable t) { return ""; }
    }
    @JavascriptInterface public boolean chatRegister(String t) {
      try {
        if (t == null || !t.matches("[0-9a-f]{32}")) return false;
        prefs.edit().putString("chat_tok", t).apply();
        return true;
      } catch (Throwable t2) { return false; }
    }

    @JavascriptInterface public boolean checkPin(String pin) {
      try {
        String s = prefs.getString("lock_salt", ""), h = prefs.getString("lock_hash", "");
        if (s.isEmpty() || h.isEmpty() || pin == null) return false;
        /* 13 Dec (أمان): ٥ محاولات غلط = قفل ٥ دقايق. قبل كده كان مفيش عدّاد خالص. */
        long until = prefs.getLong("lock_tries_until", 0);
        if (until > System.currentTimeMillis()) return false;
        if (!h.equals(pinHash(s, pin))) {
          int tries = prefs.getInt("lock_tries", 0) + 1;
          if (tries >= 5) {
            prefs.edit().putInt("lock_tries", 0)
                 .putLong("lock_tries_until", System.currentTimeMillis() + 5 * 60 * 1000L).apply();
          } else {
            prefs.edit().putInt("lock_tries", tries).apply();
          }
          return false;
        }
        prefs.edit().putInt("lock_tries", 0).remove("lock_tries_until").apply();
        unlockUi(); return true;
      } catch (Throwable t) { return false; }
    }

    /** Escape hatch: turn the lock off without a PIN. Used only by the explicit "skip" on first setup. */
    @JavascriptInterface public void skipLock() {
      try { prefs.edit().putBoolean("lock_on", false).apply(); } catch (Throwable t) {}
      unlockUi();
    }

    @JavascriptInterface public void lockNow() {
      clearWindow();
      try { prefs.edit().putBoolean("lock_on", true).apply(); } catch (Throwable t) {}
      showLock(true);
    }

    /** Forgotten PIN: clears the lock AND the saved session, so the app is never bricked but a thief gets nothing. */
    @JavascriptInterface public void forgotPin() {
      try { prefs.edit().remove("lock_salt").remove("lock_hash").remove("lock_len").putBoolean("lock_on", false).apply(); } catch (Throwable t) {}
      clearWindow();
      unlockUi();
      runOnUiThread(() -> { try { CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush(); lastLoginLoad = 0; showLogin(); } catch (Throwable t) {} });
    }

    /** 2.4.0: the fingerprint switch in settings. Off means the lock screen shows only the PIN. */
    /** 2.6.102: what the settings screen may say about the vault fingerprint, and nothing more. */
    @JavascriptInterface public String vaultBioState() {
      try {
        JSONObject o = new JSONObject();
        o.put("supported", BioVault.supported(MainActivity.this));
        o.put("ready", BioVault.ready(MainActivity.this));
        o.put("mode", BioVault.mode(MainActivity.this));
        o.put("skip", prefs.getBoolean("bio_vault_skip", false));
        o.put("open", vault != null && vault.isUnlocked());
        return o.toString();
      } catch (Throwable t) { return "{}"; }
    }
    /** Turning the vault fingerprint off deletes the wrapped key, the mode file and the keystore key. */
    @JavascriptInterface public String vaultBioOff() {
      try { BioVault.off(MainActivity.this); prefs.edit().putBoolean("bio_vault_skip", false).apply(); return "ok"; }
      catch (Throwable t) { return "err"; }
    }
    @JavascriptInterface public String setBio(boolean on) {
      try { prefs.edit().putBoolean("bio_on", on).putBoolean("bio_vault_skip", false).apply(); return "ok"; } catch (Throwable t) { return "err"; }
    }

    @JavascriptInterface public void bioPrompt() {
      runOnUiThread(() -> {
        try {
          if (android.os.Build.VERSION.SDK_INT < 28 || !bioAvailable()) { jsLock("nobio"); return; }
          if (!prefs.getBoolean("bio_on", true)) { jsLock("off"); return; }
          /* 2.6.27: once the vault-key path has failed on this phone, stop leading with it. The fingerprint
             still opens the app through the plain prompt; the vault path is retried when he unlocks the
             vault with its password or turns the fingerprint off and on in settings. */
          if (prefs.getBoolean("bio_vault_skip", false)) { plainBioPrompt(); return; }
          // 2.6.0: one prompt for both. When the vault can be opened by fingerprint, this same prompt
          // authorises the vault decrypt, so the app opens with the vault already open instead of asking twice.
          if (vault != null && vault.bioOpenable()) {
            BioVault.unwrap(MainActivity.this, "فتح One World Explained", "استخدم بصمتك، أو الرقم السري", new BioVault.Cb() {
              @Override public void ok(byte[] k) {
                /* 2.6.27: a fingerprint that worked must never destroy the biometric key.
                   The old code called BioVault.off() when the vault refused the key it had just unwrapped,
                   which deleted the keystore entry on a *successful* scan. */
                try { if (vault.acceptKey(k)) prefs.edit().putBoolean("bio_vault_skip", false).apply(); } catch (Throwable t) {}
                unlockUi();
              }
              @Override public void no(String why) {
                String w = why == null ? "err:?" : why;
                /* A dead key is a dead key: clear it so the next attempt starts clean. */
                if (w.startsWith("stale") || w.startsWith("invalid")) { try { BioVault.off(MainActivity.this); } catch (Throwable t) {} }
                if ("cancel".equals(w)) { jsLock("cancel"); return; }
                if ("lockout".equals(w)) { jsLock("lockout"); return; }
                if ("nobio".equals(w)) { jsLock("nobio"); return; }
                /* 2.6.27: every other failure - a vault key that no longer matches its wrapped copy, a keystore
                   refusal, a tag mismatch - used to end at jsLock("fail:...") with the wrapped file still on disk,
                   so every later unlock took the same broken path and the fingerprint never worked again while the
                   PIN did. Now it falls through to the plain prompt, which only needs the phone's own biometrics. */
                try { prefs.edit().putBoolean("bio_vault_skip", true).apply(); } catch (Throwable t) {}
                plainBioPrompt();
              }
            });
            return;
          }
          plainBioPrompt();
        } catch (Throwable t) { jsLock("nobio"); }
      });
    }

    /** 2.6.27: the app-lock prompt on its own, with no vault involved. Safe to call after a failed vault unwrap. */
    void plainBioPrompt() {
      runOnUiThread(() -> {
        try {
          java.util.concurrent.Executor ex = command -> runOnUiThread(command);
          android.hardware.biometrics.BiometricPrompt bp = new android.hardware.biometrics.BiometricPrompt.Builder(MainActivity.this)
            .setTitle("فتح One World Explained")
            .setSubtitle("استخدم بصمتك أو وجهك، أو الرقم السري")
            .setNegativeButton("استخدام الرقم", ex, (d, w) -> jsLock("cancel"))
            .build();
          android.os.CancellationSignal cs = new android.os.CancellationSignal();
          bp.authenticate(cs, ex, new android.hardware.biometrics.BiometricPrompt.AuthenticationCallback() {
            @Override public void onAuthenticationSucceeded(android.hardware.biometrics.BiometricPrompt.AuthenticationResult r) { unlockUi(); }
            @Override public void onAuthenticationError(int code, CharSequence msg) {
              // 11 = no biometrics enrolled, 12 = none hardware, 14 = not available, 15 = hardware unavailable
              if (code == 11 || code == 12 || code == 14 || code == 15) jsLock("nobio"); else jsLock("error");
            }
            @Override public void onAuthenticationFailed() { jsLock("failed"); }
          });
        } catch (Throwable t) { jsLock("nobio"); }
      });
    }

    // ===== v2.3.1: device-code enrollment + encrypted credential cache =====
    @JavascriptInterface public String devState() {
      try {
        String raw = store.read();
        JSONObject st = raw.isEmpty() ? new JSONObject() : new JSONObject(raw);
        JSONObject o = new JSONObject();
        o.put("enrolled", st.optString("token", "").length() > 0);
        o.put("name", st.optString("device_name", ""));
        o.put("at", st.optString("enrolled_at", ""));
        o.put("rebooted", rebooted);
        o.put("device_id", deviceId());
        o.put("creds", st.optJSONArray("credentials") != null ? st.optJSONArray("credentials").length() : 0);
        return o.toString();
      } catch (Throwable t) { return "{}"; }
    }

    @JavascriptInterface public String devRequestCode(String name) {
      try {
        JSONObject body = new JSONObject();
        body.put("device_name", name == null ? "" : name);
        body.put("device_id", deviceId());
        JSONObject r = httpCall("POST", "/api/ctl/device/code", body.toString(), "");
        int code = r.optInt("code", -1);
        JSONObject o = new JSONObject();
        o.put("ok", code >= 200 && code < 300);
        o.put("status", code);
        o.put("detail", detailOf(r.optString("body", ""), code));
        try {
          JSONObject d = new JSONObject(r.optString("body", ""));
          if (d.has("expires_in")) o.put("expires_in", d.optInt("expires_in"));
        } catch (Throwable t) {}
        return o.toString();
      } catch (Throwable t) { return "{\"ok\":false,\"status\":-1,\"detail\":\"خطأ محلي\"}"; }
    }

    @JavascriptInterface public String devEnroll(String code, String name) {
      try {
        JSONObject body = new JSONObject();
        body.put("code", code == null ? "" : code);
        body.put("device_name", name == null ? "" : name);
        body.put("device_id", deviceId());
        JSONObject r = httpCall("POST", "/api/ctl/device/enroll", body.toString(), "");
        int sc = r.optInt("code", -1);
        JSONObject o = new JSONObject();
        if (sc < 200 || sc >= 300) {
          o.put("ok", false); o.put("status", sc);
          o.put("detail", detailOf(r.optString("body", ""), sc));
          return o.toString();
        }
        String tok = "";
        try { JSONObject d = new JSONObject(r.optString("body", "")); tok = d.optString("token", ""); } catch (Throwable t) {}
        if (tok.isEmpty()) { o.put("ok", false); o.put("status", sc); o.put("detail", "السيرفر لم يرجع توكن الجهاز"); return o.toString(); }
        JSONObject saved = new JSONObject();
        saved.put("token", tok);
        saved.put("device_id", deviceId());
        saved.put("device_name", name == null ? "" : name);
        saved.put("enrolled_at", new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", java.util.Locale.US).format(new java.util.Date()));
        saved.put("credentials", new org.json.JSONArray());
        boolean wrote = store.write(saved.toString());
        rebooted = false;
        hideGate();
        o.put("ok", wrote);
        o.put("status", sc);
        if (!wrote) o.put("detail", "تعذر حفظ التوكن على هذا الجهاز");
        return o.toString();
      } catch (Throwable t) { return "{\"ok\":false,\"status\":-1,\"detail\":\"خطأ محلي\"}"; }
    }

    @JavascriptInterface public void devPasswordFallback() {
      hideGate();
      runOnUiThread(() -> { try { lastLoginLoad = 0; showLogin(); } catch (Throwable t) {} });
    }

    @JavascriptInterface public String credList() {
      try {
        String raw = store.read();
        if (raw.isEmpty()) return "[]";
        JSONObject st = new JSONObject(raw);
        org.json.JSONArray a = st.optJSONArray("credentials");
        return a == null ? "[]" : a.toString();
      } catch (Throwable t) { return "[]"; }
    }

    @JavascriptInterface public String credRefresh() {
      try {
        String raw = store.read();
        JSONObject saved = raw.isEmpty() ? new JSONObject() : new JSONObject(raw);
        String tok = saved.optString("token", "");
        JSONObject r = httpCall("GET", "/api/ctl/credentials", "", tok);
        int code = r.optInt("code", -1);
        JSONObject o = new JSONObject();
        o.put("status", code);
        if (code < 200 || code >= 300) { o.put("ok", false); o.put("detail", detailOf(r.optString("body", ""), code)); return o.toString(); }
        org.json.JSONArray rows = null;
        try {
          JSONObject d = new JSONObject(r.optString("body", ""));
          if (d.optJSONArray("credentials") != null) rows = d.optJSONArray("credentials");
          else if (d.optJSONArray("items") != null) rows = d.optJSONArray("items");
          else if (d.optJSONArray("accounts") != null) rows = d.optJSONArray("accounts");
        } catch (Throwable t) {
          try { rows = new org.json.JSONArray(r.optString("body", "")); } catch (Throwable t2) {}
        }
        if (rows == null) { o.put("ok", false); o.put("detail", "رد غير معروف من مسار كلمات المرور"); return o.toString(); }
        org.json.JSONArray clean = new org.json.JSONArray();
        for (int i = 0; i < rows.length(); i++) {
          JSONObject x = rows.optJSONObject(i); if (x == null) continue;
          JSONObject c = new JSONObject();
          String nm = first(x, new String[]{"name", "account", "label", "title", "platform", "login_ref"});
          String pl = first(x, new String[]{"platform", "platform_code", "provider", "site"});
          String un = first(x, new String[]{"username", "login", "email", "user", "account_name"});
          String pw = first(x, new String[]{"password", "secret", "pass", "value", "password_plain"});
          String uu = first(x, new String[]{"url", "link", "site_url"});
          String nt = first(x, new String[]{"note", "notes", "detail"});
          c.put("id", x.optString("id", String.valueOf(i)));
          c.put("name", nm.isEmpty() ? (pl.isEmpty() ? "حساب" : pl) : nm);
          c.put("platform", pl);
          c.put("username", un);
          c.put("secret", pw);
          c.put("url", uu);
          c.put("note", nt);
          clean.put(c);
        }
        saved.put("credentials", clean);
        boolean wrote = store.write(saved.toString());
        o.put("ok", true);
        o.put("count", clean.length());
        o.put("saved", wrote);
        o.put("at", new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", java.util.Locale.US).format(new java.util.Date()));
        return o.toString();
      } catch (Throwable t) { return "{\"ok\":false,\"status\":-1,\"detail\":\"خطأ محلي\"}"; }
    }

    @JavascriptInterface public void devRevoke() {
      new Thread(() -> {
        try {
          String raw = store.read();
          JSONObject saved = raw.isEmpty() ? new JSONObject() : new JSONObject(raw);
          String tok = saved.optString("token", "");
          JSONObject body = new JSONObject();
          body.put("device_id", deviceId());
          if (!tok.isEmpty()) httpCall("POST", "/api/ctl/device/revoke", body.toString(), tok);
        } catch (Throwable t) {}
        store.wipe();
        runOnUiThread(() -> { try { CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush(); lastLoginLoad = 0; showLogin(); } catch (Throwable t) {} });
      }).start();
    }

    @JavascriptInterface public void needLogin() { showLogin(); }
    @JavascriptInterface public void logout() {
      runOnUiThread(() -> { CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush(); showLogin(); });
    }
    /** Public read-only GET for the monitoring screen. Only Blogger feeds and the Bluesky public API; no cookies, no other hosts. */
    @JavascriptInterface public void pub(final int id, final String url) {
      new Thread(() -> {
        int code = -1; String text = "{\"detail\":\"blocked\",\"note\":\"url not in the app allowlist\"}";
        try {
          java.net.URI u = new java.net.URI(url);
          String h = u.getHost() == null ? "" : u.getHost().toLowerCase(), p = u.getPath() == null ? "" : u.getPath();
          /* 2.6.99: the app reads its own published files (plan, queue shards, register, earnings, feeds)
             straight from GitHub Pages. Read-only GET, https only, no cookies, explicit path allowlist. */
          boolean ok = "https".equals(u.getScheme()) && (("public.api.bsky.app".equals(h) && p.startsWith("/xrpc/app.bsky.feed.")) || (h.endsWith(".blogspot.com") && p.startsWith("/feeds/")) || ("msalah3003-blip.github.io".equals(h) && (p.startsWith("/empire-app/") || p.startsWith("/data/posts/") || p.startsWith("/trend-engine/") || p.startsWith("/data/trends/") || p.equals("/data/published.json") || p.equals("/data/production-line.json"))) || ("msalah3003-blip.github.io".equals(h) && p.equals("/publications_registry.json"))
              || ("oneworld-dl.m-salah3003.workers.dev".equals(h) && (p.equals("/status") || p.equals("/sitemap")))
              || ("one-world.m-salah3003.workers.dev".equals(h) && ("/api/stats.json".equals(p) || "/api/products.json".equals(p) || "/api/catalog.json".equals(p))));
          if (ok) {
            HttpURLConnection c = (HttpURLConnection) u.toURL().openConnection();
            c.setConnectTimeout(8000); c.setReadTimeout(20000); c.setInstanceFollowRedirects(true);
            c.setUseCaches(false);
            c.setRequestProperty("Accept", "application/json");
            c.setRequestProperty("Cache-Control", "no-cache");
            c.setRequestProperty("Pragma", "no-cache");
            code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
            if (in != null) while ((n = in.read(buf)) > 0 && bo.size() < 6000000) bo.write(buf, 0, n);
            text = bo.toString("UTF-8");
          }
        } catch (Exception e) { code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}"; }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
    /* ===== 2.6.129: Gmail OAuth bridge. Three narrow capabilities, each with its own allowlist. ===== */
    @JavascriptInterface public String oauthRedirect() { return OAUTH_REDIRECT; }
    @JavascriptInterface public String oauthChallenge(final String verifier) {
      try {
        java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
        byte[] d = md.digest(verifier.getBytes("US-ASCII"));
        return android.util.Base64.encodeToString(d, android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP);
      } catch (Throwable t) { return ""; }
    }
    @JavascriptInterface public String oauthRand(final int bytes) {
      try {
        byte[] b = new byte[Math.max(16, Math.min(96, bytes))];
        new java.security.SecureRandom().nextBytes(b);
        return android.util.Base64.encodeToString(b, android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP);
      } catch (Throwable t) { return ""; }
    }
    @JavascriptInterface public void oauthToken(final int id, final String url, final String body) {
      new Thread(() -> {
        int code = -1; String text = "{\"detail\":\"url not allowed\"}";
        try {
          java.net.URI u = new java.net.URI(url);
          boolean ok = "https".equals(u.getScheme()) && "oauth2.googleapis.com".equals(u.getHost())
                    && "/token".equals(u.getPath());
          if (ok) {
            HttpURLConnection c = (HttpURLConnection) u.toURL().openConnection();
            c.setRequestMethod("POST"); c.setConnectTimeout(9000); c.setReadTimeout(20000);
            c.setDoOutput(true); c.setUseCaches(false);
            c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
            c.setRequestProperty("Accept", "application/json");
            OutputStream os = c.getOutputStream(); os.write(body.getBytes("UTF-8")); os.flush(); os.close();
            code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
            if (in != null) while ((n = in.read(buf)) > 0 && bo.size() < 200000) bo.write(buf, 0, n);
            text = bo.toString("UTF-8");
          }
        } catch (Exception e) { code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}"; }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
    @JavascriptInterface public void oauthProfile(final int id, final String accessToken) {
      new Thread(() -> {
        int code = -1; String text = "{\"detail\":\"not sent\"}";
        try {
          HttpURLConnection c = (HttpURLConnection) new URL("https://gmail.googleapis.com/gmail/v1/users/me/profile").openConnection();
          c.setConnectTimeout(9000); c.setReadTimeout(20000); c.setUseCaches(false);
          c.setRequestProperty("Authorization", "Bearer " + accessToken);
          c.setRequestProperty("Accept", "application/json");
          code = c.getResponseCode();
          InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
          java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
          if (in != null) while ((n = in.read(buf)) > 0 && bo.size() < 200000) bo.write(buf, 0, n);
          text = bo.toString("UTF-8");
        } catch (Exception e) { code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}"; }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
    /* 2.6.256: قراءة GET بتوكن OAuth من على الجهاز — مقصورة على googleapis.com.
       مفيش مفتاح ولا سر في الباندل: التوكن بيتخزن مشفّر على الجهاز بس. */
    @JavascriptInterface public void oauthGet(final int id, final String url, final String accessToken) {
      new Thread(() -> {
        int code = -1; String text = "{\"detail\":\"not sent\"}";
        try {
          java.net.URL u = new java.net.URL(url);
          String host = u.getHost() == null ? "" : u.getHost().toLowerCase();
          if (!(host.equals("adsense.googleapis.com") || host.endsWith(".googleapis.com"))) throw new IllegalArgumentException("host not allowed");
          HttpURLConnection c = (HttpURLConnection) u.openConnection();
          c.setConnectTimeout(9000); c.setReadTimeout(25000); c.setUseCaches(false);
          c.setRequestProperty("Authorization", "Bearer " + accessToken);
          c.setRequestProperty("Accept", "application/json");
          code = c.getResponseCode();
          InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
          java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
          if (in != null) while ((n = in.read(buf)) > 0 && bo.size() < 400000) bo.write(buf, 0, n);
          text = bo.toString("UTF-8");
        } catch (Exception e) { code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}"; }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
    @JavascriptInterface public boolean oauthSave(final String json) { return oauthStore != null && oauthStore.write(json); }
    @JavascriptInterface public String oauthLoad() { return oauthStore == null ? "" : oauthStore.read(); }
    @JavascriptInterface public void oauthWipe() { if (oauthStore != null) oauthStore.wipe(); }
    @JavascriptInterface public String oauthDiag() {
      try { return "{\"scheme\":\"" + OAUTH_SCHEME + "\",\"has\":" + (oauthStore != null && oauthStore.has()) + ",\"unreadable\":" + (oauthStore != null && oauthStore.unreadable()) + "}"; }
      catch (Throwable t) { return "{}"; }
    }
    /** Resolve a YouTube channel avatar from the channel page itself. youtube.com only, read-only, no cookies. */
    @JavascriptInterface public void ytAvatar(final int id, final String channelId) {
      new Thread(() -> {
        int code = -1; String text = "{\"detail\":\"none\"}";
        try {
          String cid = channelId == null ? "" : channelId.trim();
          if (cid.matches("UC[A-Za-z0-9_-]{20,}")) {
            java.net.URL u = new java.net.URL("https://www.youtube.com/channel/" + cid);
            HttpURLConnection c = (HttpURLConnection) u.openConnection();
            c.setConnectTimeout(8000); c.setReadTimeout(15000); c.setInstanceFollowRedirects(true);
            c.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36");
            c.setRequestProperty("Accept-Language", "en-US,en;q=0.9");
            code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
            if (in != null) while ((n = in.read(buf)) > 0 && bo.size() < 600000) bo.write(buf, 0, n);
            String html = bo.toString("UTF-8");
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("og:image\" content=\"(https://yt3[^\"]+)\"").matcher(html);
            if (m.find()) text = "{\"url\":\"" + m.group(1) + "\"}";
          }
        } catch (Exception e) { code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}"; }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
    @JavascriptInterface public void backToLogin() {
      runOnUiThread(() -> {
        ui.loadUrl("http://app.local/index.html"); ui.setVisibility(View.GONE); lastLoginLoad = 0; showLogin();
      });
    }
    @JavascriptInterface public void req(final int id, final String method, final String path, final String body) {
      new Thread(() -> {
        int code = 0; String text = "";
        try {
          String b = MainActivity.this.base();
          String pp = path == null ? "" : path;
          /* 2.3.7: رابط مطلق (ملف التحديث على GitHub Pages) يُقرأ كما هو. المسار النسبي يبقى على السيرفر.
             كوكي الجلسة والتوكن يُرسلان فقط إلى سيرفر اللوحة، لا إلى نطاق آخر. */
          boolean abs = pp.startsWith("http://") || pp.startsWith("https://");
          String target = abs ? pp : (b + pp);
          boolean onServer = abs ? MainActivity.this.sameHostAsServer(pp) : true;
          if (!abs && b.isEmpty()) { code = 0; text = "{\"detail\":\"no server address\"}"; }
          else {
            HttpURLConnection c = (HttpURLConnection) new URL(target).openConnection();
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(8000); c.setReadTimeout(20000);
            c.setRequestMethod(method);
            /* 2.6.189: a cached latest.json used to be able to show an update banner for a version
               that was already replaced. Every read here asks for a fresh copy; GitHub Pages
               serves latest.json with max-age=600, so without this a stale file looks current. */
            c.setUseCaches(false);
            c.setRequestProperty("Cache-Control", "no-cache");
            c.setRequestProperty("Pragma", "no-cache");
            String ck = onServer ? CookieManager.getInstance().getCookie(b) : null;
            if (ck != null) {
              c.setRequestProperty("Cookie", ck);
              for (String part : ck.split(";\\s*")) if (part.startsWith("empire_csrf=")) c.setRequestProperty("X-CSRF-Token", java.net.URLDecoder.decode(part.substring(12), "UTF-8"));
            }
            if (onServer) try {
              String raw = store.read();
              if (!raw.isEmpty()) {
                String dt = new JSONObject(raw).optString("token", "");
                if (!dt.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + dt);
              }
            } catch (Throwable t) {}
            c.setRequestProperty("X-Requested-With", "empire-app");
            c.setRequestProperty("Accept", "application/json");
            if (!body.isEmpty()) {
              c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
              OutputStream os = c.getOutputStream(); os.write(body.getBytes("UTF-8")); os.close();
            }
            code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            if (in != null) { java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
              while ((n = in.read(buf)) > 0) bo.write(buf, 0, n); text = bo.toString("UTF-8"); }
          }
        } catch (Exception e) {
          code = -1; text = "{\"detail\":\"" + String.valueOf(e.getMessage()).replace("\"", "'") + "\"}";
          if (path.startsWith("/api/ctl/overview")) connectFail(String.valueOf(e.getMessage()));
        }
        final int fc = code; final String ft = text;
        runOnUiThread(() -> ui.evaluateJavascript("__r(" + id + "," + fc + "," + JSONObject.quote(ft) + ")", null));
      }).start();
    }
  }

  @Override public void onBackPressed() {
    if (lockView != null && lockView.getVisibility() == View.VISIBLE) return; // the lock cannot be dismissed with Back
    if (vaultView != null && vaultView.getVisibility() == View.VISIBLE) { vaultView.evaluateJavascript("(window.vBack&&vBack())||false", v -> { if (!"true".equals(v) && vault != null) vault.close(); }); return; }
    if (login.getVisibility() == View.VISIBLE && login.canGoBack()) login.goBack();
    else if (ui.getVisibility() == View.VISIBLE) { ui.evaluateJavascript("(typeof appBack==='function')?appBack():false", v -> { if (!"true".equals(v)) { MainActivity.super.onBackPressed(); } }); }
    else super.onBackPressed();
  }
            }
