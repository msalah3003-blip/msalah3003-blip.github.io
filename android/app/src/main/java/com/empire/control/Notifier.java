package com.empire.control;

import android.app.*;
import android.app.job.*;
import android.content.*;
import android.net.Uri;
import android.os.Build;
import android.webkit.CookieManager;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.*;
import org.json.*;

/** Local notifications: polls the site's /api/ctl through the saved login. No third-party push service. */
public class Notifier {
  static final String CH = "empire_events";

  static String base(SharedPreferences p) {
    String profile = p.getString("profile", "remote");
    String u = p.getString("url_" + profile, profile.equals("remote") ? MainActivity.REMOTE_DEFAULT : "");
    if (!u.isEmpty() && !u.startsWith("http")) u = "http://" + u;
    return u.replaceAll("/+$", "");
  }

  static String get(String b, String path) {
    try {
      HttpURLConnection c = (HttpURLConnection) new URL(b + path).openConnection();
      c.setInstanceFollowRedirects(false);
      c.setConnectTimeout(8000); c.setReadTimeout(15000);
      String ck = CookieManager.getInstance().getCookie(b);
      if (ck != null) c.setRequestProperty("Cookie", ck);
      c.setRequestProperty("X-Requested-With", "empire-app");
      c.setRequestProperty("Accept", "application/json");
      int code = c.getResponseCode();
      if (code < 200 || code >= 300) { c.disconnect(); return null; }
      InputStream in = c.getInputStream();
      ByteArrayOutputStream bo = new ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
      while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
      c.disconnect();
      return bo.toString("UTF-8");
    } catch (Exception e) { return null; }
  }

  static JSONArray list(String s, String key) {
    if (s == null) return null;
    try {
      s = s.trim();
      if (s.startsWith("[")) return new JSONArray(s);
      JSONObject o = new JSONObject(s);
      JSONArray a = o.optJSONArray(key);
      if (a == null) a = o.optJSONArray("items");
      return a;
    } catch (Exception e) { return null; }
  }

  static boolean on(SharedPreferences p, String k) { return p.getBoolean("nf_on", true) && p.getBoolean(k, true); }

  // 2.7.4: a new version has to reach a phone that never opens the app. One notification per
  // versionCode, in its own channel, and only after the APK url answers with the published size.
  static final String CH_UPD = "empire_updates";

  static void showIn(Context c, String ch, int id, String title, String text, String url) {
    if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != android.content.pm.PackageManager.PERMISSION_GRANTED) return;
    NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
    Notification.Builder b;
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(ch, "نسخ جديدة", NotificationManager.IMPORTANCE_DEFAULT));
      b = new Notification.Builder(c, ch);
    } else b = new Notification.Builder(c);
    /* 2.11.1 (point 22): a notification that carries a site link opens it in the app's own site
       browser, signed in, instead of handing it to another app's browser. */
    android.content.Intent open = url != null && url.startsWith("http")
        ? new android.content.Intent(c, SiteBrowserActivity.class).putExtra(SiteBrowserActivity.EX_URL, url)
        : new android.content.Intent(c, MainActivity.class);
    PendingIntent pi = PendingIntent.getActivity(c, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0));
    b.setSmallIcon(android.R.drawable.stat_sys_download_done).setContentTitle(title).setContentText(text)
     .setStyle(new Notification.BigTextStyle().bigText(text))
     .setAutoCancel(true).setContentIntent(pi);
    nm.notify(id, b.build());
  }

  static int installedVc(Context c) {
    try {
      android.content.pm.PackageInfo pi = c.getPackageManager().getPackageInfo(c.getPackageName(), 0);
      return android.os.Build.VERSION.SDK_INT >= 28 ? (int) pi.getLongVersionCode() : pi.versionCode;
    } catch (Throwable t) { return 0; }
  }

  /** True only when the published APK really answers: a notification for a version that is not
   *  served is worse than no notification. */
  static boolean apkReachable(String url, long size) {
    if (url == null || !url.startsWith("http")) return false;
    try {
      HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
      c.setInstanceFollowRedirects(true);
      c.setConnectTimeout(8000); c.setReadTimeout(20000);
      c.setRequestProperty("User-Agent", "empire-app/update-check");
      c.setRequestMethod("HEAD");
      int code = c.getResponseCode();
      long len = c.getContentLengthLong();
      c.disconnect();
      if (code < 200 || code >= 300) {
        HttpURLConnection g = (HttpURLConnection) new URL(url).openConnection();
        g.setInstanceFollowRedirects(true);
        g.setConnectTimeout(8000); g.setReadTimeout(20000);
        g.setRequestProperty("User-Agent", "empire-app/update-check");
        g.setRequestProperty("Range", "bytes=0-0");
        code = g.getResponseCode();
        String cr = g.getHeaderField("Content-Range");
        if (cr != null && cr.indexOf('/') > 0) {
          try { len = Long.parseLong(cr.substring(cr.indexOf('/') + 1).trim()); } catch (Exception e) {}
        }
        g.disconnect();
        if (code != 200 && code != 206) return false;
      }
      return size <= 0 || len <= 0 || len == size;
    } catch (Throwable t) { return false; }
  }

  static void checkUpdate(Context c, SharedPreferences p) {
    if (!p.getBoolean("nf_upd", true)) return;
    String body = get("https://msalah3003-blip.github.io", "/empire-app/latest.json");
    if (body == null) return;
    try {
      JSONObject o = new JSONObject(body);
      int remote = o.optInt("versionCode", 0);
      String ver = o.optString("version", "");
      String url = o.optString("url", "");
      long size = o.optLong("size", 0);
      int installed = installedVc(c);
      int last = p.getInt("nf_upd_vc", 0);
      if (!UpdRule.shouldNotify(installed, remote, last)) return;
      if (!apkReachable(url, size)) return;
      showIn(c, CH_UPD, 1005, "نسخة جديدة " + ver + " (" + remote + ")", "اضغط للتحديث: " + url, url);
      p.edit().putInt("nf_upd_vc", remote).apply();
    } catch (Throwable t) {}
  }

  static void show(Context c, int id, String title, String text) {
    if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != android.content.pm.PackageManager.PERMISSION_GRANTED) return;
    NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
    Notification.Builder b;
    if (Build.VERSION.SDK_INT >= 26) {
      nm.createNotificationChannel(new NotificationChannel(CH, "Empire", NotificationManager.IMPORTANCE_DEFAULT));
      b = new Notification.Builder(c, CH);
    } else b = new Notification.Builder(c);
    PendingIntent pi = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class), PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0));
    b.setSmallIcon(android.R.drawable.stat_notify_chat).setContentTitle(title).setContentText(text)
      .setStyle(new Notification.BigTextStyle().bigText(text)).setContentIntent(pi).setAutoCancel(true);
    nm.notify(id, b.build());
  }

  static synchronized String check(Context c, boolean test) {
    SharedPreferences p = c.getSharedPreferences("empire", Context.MODE_PRIVATE);
    if (test) { show(c, 9001, "One World Explained", "التنبيهات تعمل"); return "test"; }
    if (!p.getBoolean("nf_on", true)) return "off";
    String b = base(p);
    if (b.isEmpty()) return "nobase";
    StringBuilder log = new StringBuilder();
    // videos: finished / failed / waiting for decision
    JSONArray vs = list(get(b, "/api/ctl/videos"), "videos");
    if (vs != null) {
      boolean first = !p.contains("v_seen");
      JSONObject old = new JSONObject();
      try { old = new JSONObject(p.getString("v_seen", "{}")); } catch (Exception e) {}
      JSONObject now = new JSONObject();
      int done = 0, fail = 0, wait = 0; String dn = "", fn = "";
      for (int i = 0; i < vs.length(); i++) {
        JSONObject v = vs.optJSONObject(i); if (v == null) continue;
        String id = String.valueOf(v.opt("id")), st = v.optString("status", ""), t = v.optString("title", "فيديو #" + id);
        try { now.put(id, st); } catch (Exception e) {}
        String was = old.optString(id, "");
        if (first || st.equals(was)) continue;
        if (st.equals("published")) { done++; dn = t; }
        else if (st.contains("fail")) { fail++; fn = t; }
        else if (st.equals("awaiting_approval")) wait++;
      }
      p.edit().putString("v_seen", now.toString()).apply();
      if (done > 0 && on(p, "nf_done")) show(c, 1001, "فيديو انتهى ونُشر", done == 1 ? dn : done + " فيديوهات نُشرت");
      if (fail > 0 && on(p, "nf_fail")) show(c, 1002, "فيديو فشل", fail == 1 ? fn : fail + " فيديوهات فشلت");
      if (wait > 0 && on(p, "nf_done")) show(c, 1003, "فيديو ينتظر قرارك", wait + " بانتظار الاعتماد");
      log.append("v=").append(vs.length());
    }
    // comments: new unanswered
    JSONArray cm = list(get(b, "/api/ctl/comments?state=unanswered&platform=youtube"), "comments");
    if (cm != null) {
      boolean first = !p.contains("c_seen");
      Set<String> old = new HashSet<>(Arrays.asList(p.getString("c_seen", "").split(",")));
      StringBuilder all = new StringBuilder(); int nw = 0, dr = 0; String ex = "";
      for (int i = 0; i < cm.length(); i++) {
        JSONObject v = cm.optJSONObject(i); if (v == null) continue;
        String id = String.valueOf(v.opt("id")); all.append(id).append(",");
        if (!first && !old.contains(id)) { nw++; if (!v.optString("draft_reply", "").isEmpty()) dr++; if (ex.isEmpty()) ex = v.optString("text", v.optString("body", v.optString("comment", ""))); }
      }
      p.edit().putString("c_seen", all.toString()).apply();
      if (nw > 0 && on(p, "nf_comment")) {
        if (ex.length() > 90) ex = ex.substring(0, 90);
        show(c, 1004, nw == 1 ? "تعليق جديد بلا رد" : nw + " تعليقات جديدة بلا رد", (dr > 0 ? "مسودة الرد جاهزة. " : "") + ex);
      }
      log.append(" c=").append(cm.length());
    }
    // nightly digest after 21:00 local, once per day
    Calendar cal = Calendar.getInstance();
    String day = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(cal.getTime());
    if (on(p, "nf_digest") && cal.get(Calendar.HOUR_OF_DAY) >= 21 && !day.equals(p.getString("dg_day", ""))) {
      JSONArray pubs = list(get(b, "/api/ctl/publications"), "publications");
      int pubN = 0;
      if (pubs != null) for (int i = 0; i < pubs.length(); i++) {
        JSONObject v = pubs.optJSONObject(i);
        if (v != null && v.optString("status", "").equals("published") && v.optString("published_at", "").startsWith(day)) pubN++;
      }
      int fl = 0, aw = 0;
      if (vs != null) for (int i = 0; i < vs.length(); i++) {
        JSONObject v = vs.optJSONObject(i); if (v == null) continue;
        String st = v.optString("status", ""); if (st.contains("fail")) fl++; if (st.equals("awaiting_approval")) aw++;
      }
      int cn = cm == null ? -1 : cm.length();
      if (pubs != null || vs != null) {
        StringBuilder t = new StringBuilder();
        if (pubs != null) t.append("نُشر اليوم: ").append(pubN).append(". ");
        if (vs != null) t.append("فاشل: ").append(fl).append(". بانتظار قرارك: ").append(aw).append(". ");
        if (cn >= 0) t.append("تعليقات بلا رد: ").append(cn).append(".");
        show(c, 1005, "ملخص اليوم", t.toString().trim());
        p.edit().putString("dg_day", day).apply();
      }
    }
    try { checkUpdate(c, p); } catch (Throwable t) {}
    return log.toString();
  }

  public static class Job extends JobService {
    @Override public boolean onStartJob(final JobParameters params) {
      new Thread(() -> { try { check(getApplicationContext(), false); } catch (Throwable t) {} jobFinished(params, false); }).start();
      return true;
    }
    @Override public boolean onStopJob(JobParameters params) { return true; }
  }

  static void schedule(Context c) {
    JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
    JobInfo.Builder b = new JobInfo.Builder(7001, new ComponentName(c, Job.class))
      .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).setPeriodic(15 * 60 * 1000L);
    js.schedule(b.build());
  }
}
