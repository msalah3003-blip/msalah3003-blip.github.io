package com.empire.control;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

/**
 * 2.11.1 - point 22: his sites open INSIDE the app, signed in, and the session is still there next time.
 *
 * Before this, Android.open()/openTab() from the screens handed every site link to another app's
 * browser (a Chrome Custom Tab), so the app had no session with his sites at all and every tap started
 * from a cold, signed-out page. This activity is the app's own site browser, and it is the ONLY place a
 * web link lands:
 *
 *  - ONE WebView for the whole process. It is built on the application context and kept in a static
 *    holder, so closing the browser and opening another site does not throw the page, the history or the
 *    scrolling away. Its cookie jar is the app's CookieManager, so a sign-in on a site is the same jar
 *    the app's other WebViews read, and it is flushed to disk when the app leaves the foreground. That
 *    is what makes the session survive the app being closed and reopened.
 *  - setSupportMultipleWindows(false): a link that asks for a new window (target=_blank, window.open)
 *    opens in this same WebView instead of being dropped or thrown at another app.
 *  - Links stay in here. The one way out is a button HE presses ("متصفح"), for the pages that refuse to
 *    sign in inside any app's WebView (Google and Facebook do that on purpose). Nothing leaves the app
 *    on its own any more, which is exactly what point 22 asked for.
 *  - NO JavascriptInterface, exactly like BrowserActivity: a page cannot reach into the app.
 */
public class SiteBrowserActivity extends Activity {

  static final String EX_URL = "url";
  private static final String TAG = "EmpireSite";

  /** The one site WebView, kept for the life of the process. */
  private static WebView shared;

  private WebView web;
  private TextView bar;
  private ProgressBar prog;
  private String curUrl = "";

  /** Every http(s) link in the app comes through here, from an activity or from a notification. */
  static void open(Context c, String url) {
    if (c == null || url == null || url.trim().isEmpty()) return;
    Intent i = new Intent(c, SiteBrowserActivity.class);
    i.putExtra(EX_URL, url.trim());
    if (!(c instanceof Activity)) i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    c.startActivity(i);
  }

  @Override protected void onCreate(android.os.Bundle b) {
    super.onCreate(b);
    Intent it = getIntent();
    String url = it == null ? "" : nz(it.getStringExtra(EX_URL));
    if (url.isEmpty()) { finish(); return; }
    if (!url.matches("(?i)^https?://.*")) url = "https://" + url;
    curUrl = url;
    Log.i(TAG, "open " + url);

    getWindow().setStatusBarColor(Color.parseColor("#0b1020"));

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setBackgroundColor(Color.parseColor("#0b1020"));

    LinearLayout top = new LinearLayout(this);
    top.setOrientation(LinearLayout.HORIZONTAL);
    top.setGravity(Gravity.CENTER_VERTICAL);
    top.setBackgroundColor(Color.parseColor("#141a2e"));
    top.setPadding(dp(6), dp(6), dp(6), dp(6));

    Button back = new Button(this);
    back.setText("رجوع");
    back.setAllCaps(false);
    back.setTextSize(12);
    back.setOnClickListener(v -> { if (web != null && web.canGoBack()) web.goBack(); else finish(); });
    top.addView(back, new LinearLayout.LayoutParams(-2, -2));

    bar = new TextView(this);
    bar.setTextColor(Color.parseColor("#e8ecf8"));
    bar.setTextSize(12);
    bar.setSingleLine(true);
    bar.setText(BrowserActivity.hostOf(url));
    bar.setPadding(dp(6), 0, dp(6), 0);
    top.addView(bar, new LinearLayout.LayoutParams(0, -2, 1f));

    /* The one way out, and it is his tap: Google and Facebook refuse to sign in inside any app's
       WebView, so those pages need the browser he already has. Nothing goes there on its own. */
    Button outside = new Button(this);
    outside.setText("متصفح");
    outside.setAllCaps(false);
    outside.setTextSize(11);
    outside.setOnClickListener(v -> leaveToBrowser(curUrl));
    top.addView(outside, new LinearLayout.LayoutParams(-2, -2));

    Button close = new Button(this);
    close.setText("إغلاق");
    close.setAllCaps(false);
    close.setTextSize(12);
    close.setOnClickListener(v -> finish());
    top.addView(close, new LinearLayout.LayoutParams(-2, -2));
    root.addView(top, new LinearLayout.LayoutParams(-1, -2));

    prog = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
    prog.setMax(100);
    prog.setVisibility(View.GONE);
    root.addView(prog, new LinearLayout.LayoutParams(-1, dp(3)));

    FrameLayout holder = new FrameLayout(this);
    root.addView(holder, new LinearLayout.LayoutParams(-1, 0, 1f));

    web = shared;
    if (web != null && web.getParent() != null) ((ViewGroup) web.getParent()).removeView(web);
    if (web == null) { web = new WebView(getApplicationContext()); tune(web); shared = web; }
    holder.addView(web, new FrameLayout.LayoutParams(-1, -1));

    setContentView(root);
    if (!url.equals(web.getUrl())) web.loadUrl(url);
  }

  /** Settings that make this a site browser rather than a page viewer. */
  private void tune(WebView w) {
    w.setBackgroundColor(Color.parseColor("#0b1020"));
    WebSettings s = w.getSettings();
    s.setJavaScriptEnabled(true);
    s.setDomStorageEnabled(true);
    s.setDatabaseEnabled(true);
    s.setJavaScriptCanOpenWindowsAutomatically(true);
    /* point 22: a link asking for a new window opens here, in this same WebView. */
    s.setSupportMultipleWindows(false);
    s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    /* Some sites serve a broken page to the "wv" user agent; the app's other browsers already do this. */
    s.setUserAgentString(s.getUserAgentString().replace("; wv", ""));
    s.setUseWideViewPort(true);
    s.setLoadWithOverviewMode(true);

    CookieManager cm = CookieManager.getInstance();
    cm.setAcceptCookie(true);
    cm.setAcceptThirdPartyCookies(w, true);

    // no addJavascriptInterface anywhere in this class, on purpose.

    w.setWebChromeClient(new WebChromeClient() {
      @Override public void onProgressChanged(WebView v, int p) {
        if (prog == null) return;
        prog.setProgress(p);
        prog.setVisibility(p > 0 && p < 100 ? View.VISIBLE : View.GONE);
      }
    });

    w.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
        return handle(r.getUrl());
      }
      @Override public boolean shouldOverrideUrlLoading(WebView v, String u) {
        return handle(Uri.parse(u));
      }
      @Override public void onPageStarted(WebView v, String u, android.graphics.Bitmap f) {
        curUrl = nz(u);
        if (bar != null) bar.setText(BrowserActivity.hostOf(curUrl));
        if (prog != null) prog.setVisibility(View.VISIBLE);
      }
      @Override public void onPageFinished(WebView v, String u) {
        curUrl = nz(u);
        if (bar != null) bar.setText(BrowserActivity.hostOf(curUrl));
        if (prog != null) prog.setVisibility(View.GONE);
        /* the cookie jar is written to disk as soon as a page is done, not only when the app pauses:
           a phone that runs out of memory kills the process without a pause. */
        flush();
        Log.i(TAG, "loaded host=" + BrowserActivity.hostOf(curUrl));
      }
    });
  }

  /** true = the WebView must not load it; false = load it right here, in this same WebView. */
  private boolean handle(Uri u) {
    if (u == null) return true;
    String sc = nz(u.getScheme()).toLowerCase();
    if (sc.equals("http") || sc.equals("https") || sc.equals("about") || sc.equals("data")) return false;
    /* tel:, mailto:, intent:, market: - nothing in here can handle those, and they are not web pages. */
    try {
      Intent i = new Intent(Intent.ACTION_VIEW, u);
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      startActivity(i);
    } catch (ActivityNotFoundException e) {
      if (bar != null) bar.setText("مفيش تطبيق على الموبايل بيفتح " + sc);
    } catch (Throwable t) {}
    return true;
  }

  /** His tap on «متصفح»: the current page is handed to the phone's browser. Never automatic. */
  private void leaveToBrowser(String url) {
    if (url == null || url.isEmpty() || !url.matches("(?i)^https?://.*")) return;
    try {
      Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      startActivity(i);
    } catch (Throwable t) {
      if (bar != null) bar.setText("مفيش متصفح على الموبايل");
    }
  }

  @Override protected void onNewIntent(Intent it) {
    super.onNewIntent(it);
    setIntent(it);
    String url = it == null ? "" : nz(it.getStringExtra(EX_URL));
    if (url.isEmpty()) return;
    if (!url.matches("(?i)^https?://.*")) url = "https://" + url;
    if (web != null) web.loadUrl(url);
  }

  /** The session is written to disk when the app leaves the foreground, so it is there next launch. */
  @Override protected void onPause() {
    super.onPause();
    flush();
  }

  @Override protected void onStop() {
    super.onStop();
    flush();
  }

  @Override protected void onDestroy() {
    super.onDestroy();
    /* The WebView itself is NOT destroyed here: it belongs to the process, so the next site opens on
       top of the page he left instead of a blank browser. Only the cookies need writing down. */
    flush();
  }

  private static void flush() {
    try { CookieManager.getInstance().flush(); } catch (Throwable t) {}
  }

  @Override public void onBackPressed() {
    if (web != null && web.canGoBack()) { web.goBack(); return; }
    super.onBackPressed();
  }

  private static String nz(String s) { return s == null ? "" : s; }

  private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + .5f); }
}
