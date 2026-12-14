package com.empire.control;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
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
 * 2.11.0 - point 22: his sites open INSIDE the app, signed in, and stay signed in.
 *
 * Before this, Android.open()/openTab() from the screens handed every site link to another app's
 * browser (a Chrome Custom Tab), so the app had no session with his sites at all and every tap started
 * from a cold, signed-out page. This activity is the app's own site browser:
 *
 *  - ONE WebView for every site. Its cookie jar is the app's CookieManager, so a sign-in on a site is
 *    the same jar the app's other WebViews read, and it is flushed to disk when the app goes to the
 *    background. That is what makes the session survive the app being closed and reopened.
 *  - setSupportMultipleWindows(false): a link that asks for a new window (target=_blank, window.open)
 *    opens in this same WebView instead of being dropped or thrown at another app.
 *  - Links stay in here. Only a non-web scheme (mailto:, tel:, intent:) leaves the app, because there
 *    is nothing in here that can handle it.
 *  - NO JavascriptInterface, exactly like BrowserActivity: a page cannot reach into the app.
 *
 * The activity is singleTask with a WebView kept in a static holder, so returning to it reuses the
 * same page and history instead of rebuilding a browser each time.
 */
public class SiteBrowserActivity extends Activity {

  static final String EX_URL = "url";

  private static WebView shared;

  private WebView web;
  private TextView bar;
  private ProgressBar prog;
  private String curUrl = "";

  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    Intent it = getIntent();
    String url = it == null ? "" : nz(it.getStringExtra(EX_URL));
    if (url.isEmpty()) { finish(); return; }
    if (!url.matches("(?i)^https?://.*")) url = "https://" + url;
    curUrl = url;

    getWindow().setStatusBarColor(Color.parseColor("#0b1020"));

    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setBackgroundColor(Color.parseColor("#0b1020"));

    LinearLayout top = new LinearLayout(this);
    top.setOrientation(LinearLayout.HORIZONTAL);
    top.setGravity(Gravity.CENTER_VERTICAL);
    top.setBackgroundColor(Color.parseColor("#141a2e"));
    top.setPadding(dp(8), dp(6), dp(8), dp(6));

    Button back = new Button(this);
    back.setText("رجوع");
    back.setAllCaps(false);
    back.setTextSize(13);
    back.setOnClickListener(v -> { if (web != null && web.canGoBack()) web.goBack(); else finish(); });
    top.addView(back, new LinearLayout.LayoutParams(-2, -2));

    bar = new TextView(this);
    bar.setTextColor(Color.parseColor("#e8ecf8"));
    bar.setTextSize(13);
    bar.setSingleLine(true);
    bar.setText(BrowserActivity.hostOf(url));
    bar.setPadding(dp(10), 0, dp(10), 0);
    top.addView(bar, new LinearLayout.LayoutParams(0, -2, 1f));

    Button close = new Button(this);
    close.setText("إغلاق");
    close.setAllCaps(false);
    close.setTextSize(13);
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
    if (web == null) { web = new WebView(this); tune(web); shared = web; }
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

    w.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
        return handle(r.getUrl());
      }
      @Override public boolean shouldOverrideUrlLoading(WebView v, String u) {
        return handle(Uri.parse(u));
      }
      @Override public void onPageStarted(WebView v, String u, android.graphics.Bitmap f) {
        curUrl = nz(u);
        bar.setText(BrowserActivity.hostOf(curUrl));
        prog.setVisibility(View.VISIBLE);
      }
      @Override public void onPageFinished(WebView v, String u) {
        curUrl = nz(u);
        bar.setText(BrowserActivity.hostOf(curUrl));
        prog.setVisibility(View.GONE);
        try { CookieManager.getInstance().flush(); } catch (Throwable t) {}
      }
    });
  }

  /** true = the WebView must not load it (it left the app); false = load it right here. */
  private boolean handle(Uri u) {
    if (u == null) return true;
    String sc = nz(u.getScheme()).toLowerCase();
    if (sc.equals("http") || sc.equals("https") || sc.equals("about") || sc.equals("data")) return false;
    try {
      Intent i = new Intent(Intent.ACTION_VIEW, u);
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      startActivity(i);
    } catch (ActivityNotFoundException e) {
      bar.setText("مفيش تطبيق على الموبايل بيفتح " + sc);
    } catch (Throwable t) {}
    return true;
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
    try { CookieManager.getInstance().flush(); } catch (Throwable t) {}
  }

  @Override protected void onDestroy() {
    super.onDestroy();
    if (isFinishing()) {
      try { CookieManager.getInstance().flush(); } catch (Throwable t) {}
      try { if (shared != null) { shared.stopLoading(); if (shared.getParent() != null) ((ViewGroup) shared.getParent()).removeView(shared); shared.destroy(); } } catch (Throwable t) {}
      shared = null;
    }
  }

  @Override public void onBackPressed() {
    if (web != null && web.canGoBack()) { web.goBack(); return; }
    super.onBackPressed();
  }

  private static String nz(String s) { return s == null ? "" : s; }

  private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + .5f); }
}
