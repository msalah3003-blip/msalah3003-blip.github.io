package com.empire.control;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;

/**
 * 2.6.0: the in-app browser.
 *
 * SECURITY CONSTRAINT, do not relax: this WebView gets NO JavascriptInterface. A page that could call into
 * the app could ask it for a stored password, and then any phishing page he opened would have them. The fill
 * is pushed from here into the page, once, and the secret is dropped immediately afterwards.
 *
 * The fill only ever runs on the entry's own host. If the page's host does not match the entry's stored
 * address the fill refuses, on purpose: that refusal is the reason a stored password is safer than typing it.
 *
 * The stored address is often the site's marketing page while the login lives at publishers.<site> or
 * <site>/login, so when the page has no login form the activity follows the site's own sign-in link, once,
 * and only when that link is on the entry's own host. Four outcomes are kept apart on the strip, because
 * "this page has no login form" and "I opened the wrong page" need different fixes.
 */
public class BrowserActivity extends Activity {

  static final String EX_URL = "url", EX_USER = "u", EX_PASS = "p", EX_NAME = "n", EX_ID = "i";

  private WebView web;
  private TextView strip;
  private String host = "", user = "", pass = "", name = "";
  private boolean pendingFill = false;
  /* 2.6.119: password capture and the sign-in log. Pulled by this class on a timer through evaluateJavascript:
     the page still gets no interface. capPass lives in memory only, is never logged, and is dropped on pause. */
  private String entryId = "", capPass = "", capUser = "", capHost = "", curUrl = "";
  private boolean armed = false, navSinceArm = false, loading = false, lastLoginPage = false, exitLogged = false, dialogOpen = false;
  private Button saveBtn;
  private final Handler tick = new Handler(Looper.getMainLooper());
  private final Runnable poll = new Runnable() { @Override public void run() { probe(); tick.postDelayed(this, 1000); } };
  private boolean followed = false;   // the sign-in link is followed at most once
  private int attempts = 0;           // one re-try for pages that draw their form after load

  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    Intent it = getIntent();
    String url = it == null ? null : it.getStringExtra(EX_URL);
    user = it == null ? "" : nz(it.getStringExtra(EX_USER));
    pass = it == null ? "" : nz(it.getStringExtra(EX_PASS));
    name = it == null ? "" : nz(it.getStringExtra(EX_NAME));
    entryId = it == null ? "" : nz(it.getStringExtra(EX_ID));
    if (url == null || url.isEmpty()) { finish(); return; }
    host = hostOf(url);
    pendingFill = false;   // 2.6.54: never fill on load; only the fill button starts a fill

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setBackgroundColor(Color.parseColor("#0b1020"));

    // ---- the strip: always visible, one line, never a silent fill ----
    LinearLayout bar = new LinearLayout(this);
    bar.setOrientation(LinearLayout.HORIZONTAL);
    bar.setGravity(Gravity.CENTER_VERTICAL);
    bar.setBackgroundColor(Color.parseColor("#141a2e"));
    bar.setPadding(dp(12), dp(8), dp(8), dp(8));

    strip = new TextView(this);
    strip.setTextColor(Color.parseColor("#e8ecf8"));
    strip.setTextSize(13);
    strip.setSingleLine(false);
    strip.setMaxLines(3);
    strip.setText(name.isEmpty() ? "جارٍ فتح الموقع…" : ("جارٍ فتح " + name + "…"));
    bar.addView(strip, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

    /* 2.6.54: the fill is his tap, not a side effect of opening the page. */
    final Button fill = new Button(this);
    fill.setText("تعبئة");
    fill.setAllCaps(false);
    fill.setTextSize(13);
    fill.setEnabled(!(pass.isEmpty() && user.isEmpty()));
    fill.setOnClickListener(v -> { attempts = 0; doFill(); });
    bar.addView(fill, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

    saveBtn = new Button(this);
    saveBtn.setText("حفظ الباسورد");
    saveBtn.setAllCaps(false);
    saveBtn.setTextSize(12);
    saveBtn.setEnabled(false);
    saveBtn.setOnClickListener(v -> autoSave());
    bar.addView(saveBtn, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

    Button close = new Button(this);
    close.setText("إغلاق");
    close.setAllCaps(false);
    close.setTextSize(13);
    close.setOnClickListener(v -> finish());
    bar.addView(close, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

    web = new WebView(this);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true);
    s.setDomStorageEnabled(true);
    s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    s.setUserAgentString(s.getUserAgentString().replace("; wv", ""));
    // no addJavascriptInterface anywhere in this class. See the class comment.

    CookieManager cm = CookieManager.getInstance();
    cm.setAcceptCookie(true);
    cm.setAcceptThirdPartyCookies(web, true);

    web.setWebViewClient(new WebViewClient() {
      @Override public void onPageStarted(WebView v, String u, android.graphics.Bitmap f) {
        loading = true; curUrl = nz(u);
        if (armed) navSinceArm = true;
      }
      @Override public void onPageFinished(WebView v, String u) {
        loading = false; curUrl = nz(u);
        if (pendingFill) { pendingFill = false; doFill(); }
      }
    });
    root.addView(web, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
    setContentView(root);
    web.loadUrl(url);
    if (!(pass.isEmpty() && user.isEmpty()))
      say("الصفحة مفتوحة. لما تلاقي حقول الدخول اضغط «تعبئة» فوق. مفيش حاجة بتتعبأ لوحدها.");
  }

  /** Pushed, never pulled: the values go into the page's own fields and are not left anywhere. */
  private void doFill() {
    if (pass.isEmpty() && user.isEmpty()) { say("لا يوجد اسم مستخدم أو كلمة مرور لهذا الحساب. أضفهما من الخزنة ثم افتح الحساب مرة أخرى."); return; }
    String js = script();
    if (js == null) { say("تعذر التعبئة في هذه الصفحة. يمكنك الكتابة بنفسك."); pass = ""; return; }
    web.evaluateJavascript(js, value -> {
      String r = value == null ? "" : value.replace("\"", "").trim();
      onResult(r);
    });
  }

  private void onResult(String r) {
    if (r.startsWith("go:")) { follow(r.substring(3)); return; }

    if ("ok".equals(r)) {
      say("عُبِّئ من: " + who() + " — اضغط زر الدخول في الموقع. لم أرسل شيئا.");
      pass = "";
    } else if ("nouser".equals(r)) {
      say("عُبِّئت كلمة المرور فقط: لم أجد حقل اسم المستخدم في هذه الصفحة. عُبِّئ من: " + who());
      pass = "";
    } else if ("step1".equals(r)) {
      say("هذه الشاشة الأولى من دخول ذي شاشتين: عُبِّئ البريد فقط. اضغط التالي واكتب كلمة المرور بنفسك.");
      pass = "";
    } else if ("nomatch".equals(r)) {
      say("هذا الموقع ليس موقع هذا الحساب. لم أعُبِّئ شيئا. افتح الحساب من رابطه المحفوظ.");
      pass = "";
    } else if ("pwhidden".equals(r)) {
      say("هذه صفحة دخول لكن حقل كلمة المرور مخفي الآن. لم أعُبِّئ شيئا؛ اكتب البيانات بنفسك.");
      pass = "";
    } else if ("notlogin".equals(r) || "err".equals(r)) {
      if (attempts < 1) {                       // the form may still be drawing
        attempts++;
        say("جارٍ البحث عن حقول الدخول…");
        new Handler(Looper.getMainLooper()).postDelayed(this::doFill, 1400);
        return;
      }
      say("هذه ليست صفحة دخول، ولم أجد رابط دخول فيها. افتح الحساب من رابطه الصحيح.");
      pass = "";
    } else {
      say("تعذر التعبئة في هذه الصفحة. يمكنك الكتابة بنفسك.");
      pass = "";
    }
  }

  /** The site's own sign-in link, followed once, and only if it is still the entry's own host. */
  private void follow(String url) {
    String h = hostOf(url);
    if (followed || url.isEmpty() || !sameHost(norm(host), norm(h))) {
      say(followed
          ? "فتحت رابط الدخول لكن الصفحة ليست صفحة دخول. اكتب البيانات بنفسك."
          : "هذه ليست صفحة دخول، ولم أجد رابط دخول فيها. افتح الحساب من رابطه الصحيح.");
      pass = "";
      return;
    }
    followed = true;
    pendingFill = false;   // page reloaded; the fill still waits for his tap
    attempts = 0;
    say("فتحت رابط الدخول من الصفحة. اضغط «تعبئة» لما تلاقي حقول الدخول.");
    web.loadUrl(url);
  }

  private String who() { return name.isEmpty() ? "الحساب المحفوظ" : name; }

  /** The fill script lives in assets/fill.js so the file that is tested is the file that ships. */
  private String script() {
    String raw = asset("fill.js");
    if (raw == null) return null;
    return raw.replace("__WANT__", JSONObject.quote(norm(host)))
              .replace("__USER__", JSONObject.quote(nz(user)))
              .replace("__PASS__", JSONObject.quote(nz(pass)));
  }

  private String asset(String n) {
    try (InputStream in = getAssets().open(n)) {
      ByteArrayOutputStream bo = new ByteArrayOutputStream();
      byte[] buf = new byte[4096];
      int r;
      while ((r = in.read(buf)) > 0) bo.write(buf, 0, r);
      return new String(bo.toByteArray(), "UTF-8");
    } catch (Throwable t) { return null; }
  }

  private void say(String t) { if (strip != null) strip.setText(t); }

  private static String nz(String s) { return s == null ? "" : s; }

  private static String norm(String h) {
    String x = nz(h).toLowerCase();
    if (x.startsWith("www.")) x = x.substring(4);
    return x;
  }

  /** Host equality is parent-or-child, never a suffix string test: evil-adsterra.com is not adsterra.com. */
  static boolean sameHost(String w, String h) {
    if (w == null || h == null || w.isEmpty() || h.isEmpty()) return false;
    if (h.equals(w) || h.equals("www." + w) || w.equals("www." + h)) return true;
    if (h.length() > w.length() && h.endsWith("." + w)) return true;
    if (w.length() > h.length() && w.endsWith("." + h)) return true;
    return false;
  }

  static String hostOf(String url) {
    try {
      String u = url.trim();
      int i = u.indexOf("://");
      if (i >= 0) u = u.substring(i + 3);
      int s = u.indexOf('/');
      if (s >= 0) u = u.substring(0, s);
      int a = u.lastIndexOf('@');          // drop any user:pass@ before the port is cut
      if (a >= 0) u = u.substring(a + 1);
      int c = u.indexOf(':');
      if (c >= 0) u = u.substring(0, c);
      return u;
    } catch (Throwable t) { return ""; }
  }

  private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + .5f); }

  @Override public void onBackPressed() {
    if (web != null && web.canGoBack()) { web.goBack(); return; }
    super.onBackPressed();
  }

  @Override protected void onResume() { super.onResume(); tick.removeCallbacks(poll); tick.postDelayed(poll, 1000); }

  @Override protected void onPause() {
    super.onPause();
    tick.removeCallbacks(poll);
    try { CookieManager.getInstance().flush(); } catch (Throwable t) {}
    pass = "";
    if (isFinishing()) logLeft();
    capPass = ""; capUser = ""; armed = false;
  }

  /** The page was a sign-in page when he left, and no attempt was read: the log says he left. */
  private void logLeft() {
    if (exitLogged) return;
    exitLogged = true;
    if (lastLoginPage) LoginLog.add(this, hostOf(curUrl.isEmpty() ? host : curUrl), name, LoginLog.LEFT);
  }

  /** One read of the page. The password value stays in capPass, never in a string that is logged or shown. */
  private void probe() {
    if (web == null || loading || dialogOpen) return;
    final String js = asset("capture.js");
    if (js == null) return;
    web.evaluateJavascript(js, value -> {
      try {
        if (value == null || value.length() < 2) return;
        Object o = new org.json.JSONTokener(value).nextValue();
        if (!(o instanceof String)) return;
        onProbe(new JSONObject((String) o));
      } catch (Throwable t) { /* a page that cannot be read is simply not read */ }
    });
  }

  private void onProbe(JSONObject o) {
    if (o.optInt("err", 0) == 1) return;
    boolean pwField = o.optBoolean("pwField", false);
    String pw = o.optString("pw", ""), us = o.optString("user", "");
    lastLoginPage = pwField;
    if (!us.isEmpty()) capUser = us;
    if (pwField && !pw.isEmpty()) {
      capPass = pw; capHost = hostOf(curUrl.isEmpty() ? host : curUrl); armed = true; navSinceArm = false;
      if (saveBtn != null) saveBtn.setEnabled(true);
      return;
    }
    /* A typed password was there. It is an attempt once the page has moved on (new page, or the form went away). */
    if (armed && (navSinceArm || !pwField)) {
      boolean otp = o.optBoolean("otp", false);
      String res = otp ? LoginLog.CODE : (pwField ? LoginLog.FAIL : LoginLog.OK);
      LoginLog.add(this, capHost, name, res);
      armed = false; navSinceArm = false;
      say(otp ? "الموقع طلب كود تحقق. اتسجّلت المحاولة." : (pwField ? "الدخول ما نجحش في ظاهر الصفحة. اتسجّلت المحاولة." : "الدخول بدا ناجح. اتسجّلت المحاولة."));
      if (!LoginLog.FAIL.equals(res)) autoSave();
    }
  }

  /* 2.6.135: his rule, in his words - every password entered goes into the vault immediately.
     So the save is not a button he has to remember: the moment the sign-in page is left with a typed
     password, it is written. The save is never silent - the strip always says what happened.
     If the vault is locked at that instant, the fingerprint prompt opens right here and the save follows
     the key; the typed password waits in memory only until that moment, and onPause still drops it. */
  private void autoSave() {
    if (capPass.isEmpty()) { say("اكتب الباسورد في الصفحة الأول، وأول ما تسيب صفحة الدخول بيتحفظ لوحده."); return; }
    final VaultBridge vb = MainActivity.VB;
    if (vb == null) { say("الخزنة مش متاحة في التطبيق دلوقتي. ما اتحفظش حاجة."); dropCap(); return; }
    final String h = capHost.isEmpty() ? hostOf(host) : capHost;
    JSONObject st = vb.browserCredStatus(entryId, h, capPass);
    final String state = st.optString("state", "locked");
    final String eid = st.optString("id", ""), ename = st.optString("name", h);
    if ("same".equals(state)) { say("الباسورد المحفوظ لـ«" + ename + "» هو نفسه. ما اتغيّرش شيء."); dropCap(); return; }
    if ("locked".equals(state) || "err".equals(state)) { askUnlock(h); return; }
    saveNow(vb, eid, h, ename);
  }

  /** The write itself. The old password stays inside the entry as prevPass when it changes. */
  private void saveNow(final VaultBridge vb, final String eid, final String h, final String ename) {
    String r = vb.browserCredSave(eid, h, capUser, capPass);
    if (r.startsWith("ok:")) say("اتحفظ في الخزنة على «" + ename + "». الباسورد اللي كتبته بقى جوه الخزنة.");
    else if ("locked".equals(r)) { askUnlock(h); return; }
    else say("تعذر الحفظ. ما اتغيّرش شيء في الخزنة.");
    dropCap();
  }

  private void dropCap() { capPass = ""; if (saveBtn != null) saveBtn.setEnabled(false); }

  /* Locked at the moment of the sign-in: ask for the fingerprint in place, keep the typed password in
     memory for that moment only, then save. With no fingerprint on the phone the strip says plainly that
     nothing was saved and what to do instead. */
  private void askUnlock(final String h) {
    final VaultBridge vb = MainActivity.VB;
    if (vb == null || !BioVault.ready(this)) {
      say("الخزنة مقفولة ومفيش بصمة متاحة. افتح الخزنة من التطبيق وبعدها اعمل الدخول تاني — هيتحفظ لوحده. ما اتحفظش حاجة.");
      dropCap();
      return;
    }
    say("الخزنة مقفولة. بصّم عشان الباسورد يتسجل دلوقتي.");
    dialogOpen = true;
    vb.unlockBioNow(
      () -> runOnUiThread(() -> {
        dialogOpen = false;
        VaultBridge v2 = MainActivity.VB;
        if (v2 == null) { say("الخزنة اتفتحت لكن الجسر مش متاح. ما اتحفظش حاجة."); dropCap(); return; }
        JSONObject st = v2.browserCredStatus(entryId, h, capPass);
        String ename = st.optString("name", h);
        if ("same".equals(st.optString("state", ""))) { say("الباسورد المحفوظ لـ«" + ename + "» هو نفسه. ما اتغيّرش شيء."); dropCap(); return; }
        saveNow(v2, st.optString("id", ""), h, ename);
      }),
      () -> runOnUiThread(() -> {
        dialogOpen = false;
        say("الفتح بالبصمة ما تمّش. الباسورد لسه هنا — دوس «حفظ الباسورد» فوق.");
      }));
  }
}
