package com.empire.control;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.PersistableBundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * 2.5.0: the on-device credential vault. Attached ONLY to the vault WebView (as "Vault"), never to the
 * main UI or the lock screen. FAILS CLOSED: no secret means no key means no vault; every path that
 * would open it without the secret returns an error instead. The key and the decrypted entries live
 * in memory only while unlocked and are wiped on lock. Nothing here logs, toasts or reports a secret.
 */
class VaultBridge {
  static final int REQ_EXPORT = 7101, REQ_IMPORT = 7102, REQ_LIST = 7103;
  private final Activity act;
  private final File file, tmp, bak;
  private final SharedPreferences tp;
  private WebView web;
  private byte[] key, salt; private int iter;
  private JSONArray entries;
  private volatile boolean busy = false;
  boolean safPending = false;
  private String pendingId, pendingBlob, pendingPass, pendingSecret;
  private long clipToken = 0;
  private final Handler ui = new Handler(Looper.getMainLooper());

  VaultBridge(Activity a) {
    act = a;
    file = new File(a.getFilesDir(), "vault.bin"); tmp = new File(a.getFilesDir(), "vault.tmp"); bak = new File(a.getFilesDir(), "vault.bak");
    tp = a.getSharedPreferences("vault_t", Context.MODE_PRIVATE);
  }
  void attach(WebView w) { web = w; }
  boolean isBusy() { return busy; }
  void setBusy(boolean b) { busy = b; }
  /* 2.6.29: one unlock lasts an hour. The key stays in memory only - nothing is written to disk -
     and it is wiped the moment the window is over, or on the next background after it. */
  static final long WINDOW_MS = 3600000L;
  private volatile long openUntil = 0;
  long windowUntil() { return openUntil; }
  boolean isUnlocked() { return key != null && entries != null && System.currentTimeMillis() <= openUntil; }

  // ---------- plumbing ----------
  private void res(final String id, final String r) {
    ui.post(() -> { try { if (web != null) web.evaluateJavascript("window.__vres&&__vres(" + JSONObject.quote(id) + "," + JSONObject.quote(r) + ")", null); } catch (Throwable t) {} });
  }
  private String readBlob() {
    try {
      File f = file.exists() ? file : (bak.exists() ? bak : null);
      if (f == null) return null;
      try (InputStream in = new FileInputStream(f)) { return new String(readAll(in, 8 << 20), StandardCharsets.UTF_8); }
    } catch (Throwable t) { return null; }
  }
  private static byte[] readAll(InputStream in, int max) throws Exception {
    ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[8192]; int n;
    while ((n = in.read(b)) > 0) { o.write(b, 0, n); if (o.size() > max) throw new Exception("big"); }
    return o.toByteArray();
  }
  /** Seal with the in-memory key and write atomically. Memory is only replaced after the write succeeded. */
  private boolean persist(JSONArray next) {
    try {
      String blob = VaultCore.seal(new JSONObject().put("entries", next).toString(), key, salt, iter);
      try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(blob.getBytes(StandardCharsets.UTF_8)); o.flush(); o.getFD().sync(); }
      if (file.exists()) { bak.delete(); file.renameTo(bak); }
      if (!tmp.renameTo(file)) { if (!file.exists() && bak.exists()) bak.renameTo(file); return false; }
      entries = next; return true;
    } catch (Throwable t) { return false; }
  }
  private void wipe() {
    if (key != null) Arrays.fill(key, (byte) 0);
    key = null; openUntil = 0; salt = null; entries = null;
  }
  private long waitSecs() {
    int n = tp.getInt("n", 0); if (n < 5) return 0;
    long need = Math.min(300, 5L << Math.min(n - 5, 6)), el = (System.currentTimeMillis() - tp.getLong("t", 0)) / 1000;
    return Math.max(0, need - el);
  }
  private int find(JSONArray a, String id) {
    for (int i = 0; i < a.length(); i++) if (id.equals(a.optJSONObject(i).optString("id"))) return i;
    return -1;
  }
  private JSONArray copyOf(JSONArray a) throws Exception { return new JSONArray(a.toString()); }

  // ---------- state and lock ----------
  @JavascriptInterface public String state() {
    try {
      return new JSONObject().put("exists", file.exists() || bak.exists()).put("unlocked", isUnlocked()).put("until", openUntil)
        .put("wait", waitSecs()).put("minLen", 8).put("bio", bioOn()).put("biofail", tp.getInt("bio_fail", 0)).toString();
    } catch (Throwable t) { return "{}"; }
  }
  @JavascriptInterface public void lock() { wipe(); }

  /** Closes the overlay and wipes the key. The one way out of the vault screen. */
  @JavascriptInterface public void close() { wipe(); if (act instanceof MainActivity) ((MainActivity) act).hideVault(); }

  void onBackground() { if (!safPending && System.currentTimeMillis() > openUntil) wipe(); }

  // ---------- create / unlock (async: PBKDF2 takes a moment) ----------
  @JavascriptInterface public void create(final String secret, final String id) {
    if (busy) { res(id, "err:busy"); return; }
    busy = true;
    new Thread(() -> { try {
      if (file.exists() || bak.exists()) { res(id, "err:exists"); return; }
      if (secret == null || secret.length() < 8) { res(id, "err:short"); return; }
      salt = VaultCore.random(16); iter = VaultCore.ITER;
      key = VaultCore.deriveKey(secret, salt, iter);
      openUntil = System.currentTimeMillis() + WINDOW_MS;
      entries = new JSONArray();
      if (!persist(new JSONArray())) { wipe(); res(id, "err:write"); return; }
      res(id, "ok");
    } catch (Throwable t) { wipe(); res(id, "err:fail"); } finally { busy = false; } }).start();
  }

  @JavascriptInterface public void unlock(final String secret, final String id) {
    if (busy) { res(id, "err:busy"); return; }
    final long w = waitSecs(); if (w > 0) { res(id, "wait:" + w); return; }
    busy = true;
    new Thread(() -> { try {
      String blob = readBlob(); if (blob == null) { res(id, "err:missing"); return; }
      if (secret == null || secret.isEmpty()) { res(id, "bad"); return; }
      byte[] s = VaultCore.saltOf(blob); int it = VaultCore.iterOf(blob);
      byte[] k = VaultCore.deriveKey(secret, s, it);
      String plain = VaultCore.openWithKey(blob, k);
      if (plain == null) {
        Arrays.fill(k, (byte) 0);
        tp.edit().putInt("n", tp.getInt("n", 0) + 1).putLong("t", System.currentTimeMillis()).apply();
        long w2 = waitSecs(); res(id, w2 > 0 ? "wait:" + w2 : "bad"); return;
      }
      tp.edit().putInt("n", 0).apply();
      wipe(); key = k; salt = s; iter = it; entries = new JSONObject(plain).getJSONArray("entries");
      openUntil = System.currentTimeMillis() + WINDOW_MS;
      res(id, "ok");
    } catch (Throwable t) { wipe(); res(id, "err:fail"); } finally { busy = false; } }).start();
  }

  // ---------- 2.6.0: the fingerprint path ----------
  /** "on" = a wrapped key exists, "off" = supported but not set up, "no" = no biometric on this phone. */
  @JavascriptInterface public String bioOn() {
    try {
      if (!BioVault.supported(act)) return "no";
      return BioVault.ready(act) ? "on" : "off";
    } catch (Throwable t) { return "no"; }
  }

  /** Called from the unlocked vault: wrap the in-memory key under the keystore key, after a real prompt. */
  @JavascriptInterface public void bioEnable(final String id) {
    if (!isUnlocked() || key == null) { res(id, "err:locked"); return; }
    if (!BioVault.supported(act)) { res(id, "bio:nobio"); return; }
    final byte[] k = key.clone();
    BioVault.wrap(act, k, new BioVault.Cb() {
      @Override public void ok(byte[] ignored) { Arrays.fill(k, (byte) 0); tp.edit().putInt("bio_fail", 0).apply(); Diag.log("bio enabled"); res(id, "ok"); }
      @Override public void no(String why) { Arrays.fill(k, (byte) 0); Diag.log("bio enable failed " + why); res(id, "bio:" + why); }
    });
  }

  /** How many times the fingerprint has failed on this device; the screen puts the password first after that. */
  private void bumpBioFail() { try { tp.edit().putInt("bio_fail", tp.getInt("bio_fail", 0) + 1).apply(); } catch (Throwable t) {} }

  /** "a" = per-use key, "b" = 30 second window. The screen names the mode it is actually using. */
  @JavascriptInterface public String bioMode() { try { return BioVault.mode(act); } catch (Throwable t) { return "a"; } }

  @JavascriptInterface public String bioOff() {
    try { BioVault.off(act); return "ok"; } catch (Throwable t) { return "err"; }
  }

  /** 2.6.4: which build is on the phone, asked once instead of guessed. */
  @JavascriptInterface public String version() {
    try {
      android.content.pm.PackageInfo pi = act.getPackageManager().getPackageInfo(act.getPackageName(), 0);
      long vc = android.os.Build.VERSION.SDK_INT >= 28 ? pi.getLongVersionCode() : pi.versionCode;
      return pi.versionName + " (" + vc + ")";
    } catch (Throwable t) { return "?"; }
  }

  /** 2.6.4: device and keystore facts for the fingerprint path. No secret, no fingerprint data. */
  @JavascriptInterface public String diag() { try { return BioVault.diag(act); } catch (Throwable t) { return "diag " + t.getClass().getSimpleName(); } }

  /** 2.6.5: the report he can send or copy. Plain text, metadata and log lines only, never a secret. */
  @JavascriptInterface public String report() {
    try { return Diag.report(act); } catch (Throwable t) { return "report " + t.getClass().getSimpleName(); }
  }

  @JavascriptInterface public void shareReport(final String id) {
    try {
      final String text = Diag.report(act);
      ui.post(() -> {
        try {
          Intent send = new Intent(Intent.ACTION_SEND);
          send.setType("text/plain");
          send.putExtra(Intent.EXTRA_SUBJECT, "One World Explained " + Diag.version(act));
          send.putExtra(Intent.EXTRA_TEXT, text);
          Intent chooser = Intent.createChooser(send, "\u0625\u0631\u0633\u0627\u0644 \u062a\u0642\u0631\u064a\u0631 One World Explained");
          chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
          act.startActivity(chooser);
          Diag.log("report shared");
          res(id, "ok");
        } catch (Throwable t) { Diag.log("report share failed " + t.getClass().getSimpleName()); res(id, "err:fail"); }
      });
    } catch (Throwable t) { res(id, "err:fail"); }
  }

  @JavascriptInterface public String copyReport() {
    try {
      ClipboardManager cm = (ClipboardManager) act.getSystemService(Context.CLIPBOARD_SERVICE);
      if (cm == null) return "err";
      cm.setPrimaryClip(ClipData.newPlainText("One World Explained report", Diag.report(act)));
      Diag.log("report copied");
      return "ok";
    } catch (Throwable t) { return "err"; }
  }

  /** Open the vault with a fingerprint. The key arrives only after the keystore authorised the decrypt. */
  @JavascriptInterface public void unlockBio(final String id) {
    if (busy) { res(id, "err:busy"); return; }
    if (!BioVault.ready(act)) { res(id, "bio:off"); return; }
    busy = true;
    BioVault.unwrap(act, new BioVault.Cb() {
      @Override public void ok(byte[] k) {
        try {
          boolean good = acceptKey(k);
          if (good) tp.edit().putInt("bio_fail", 0).apply();
          res(id, good ? "ok" : "bio:stale");
        }
        catch (Throwable t) { res(id, "err:fail"); }
        finally { busy = false; }
      }
      @Override public void no(String why) {
        busy = false;
        String w = why == null ? "err:?" : why;
        Diag.log("bio unlock failed " + w);
        if (w.startsWith("err")) bumpBioFail();
        if (w.startsWith("stale") || w.startsWith("invalid")) { BioVault.off(act); bumpBioFail(); }
        res(id, "bio:" + w);
      }
    });
  }

  /** 2.6.135: the in-app browser's automatic save has no web callback, so the fingerprint unlock
   *  reports back here instead of through a bridge id. Same key, same acceptKey path, same fail counting. */
  void unlockBioNow(final Runnable onOk, final Runnable onNo) {
    if (busy) { if (onNo != null) onNo.run(); return; }
    if (!BioVault.ready(act)) { if (onNo != null) onNo.run(); return; }
    busy = true;
    BioVault.unwrap(act, new BioVault.Cb() {
      @Override public void ok(byte[] k) {
        boolean good = false;
        try { good = acceptKey(k); if (good) tp.edit().putInt("bio_fail", 0).apply(); }
        catch (Throwable t) { good = false; }
        finally { busy = false; }
        if (good) { if (onOk != null) onOk.run(); } else if (onNo != null) onNo.run();
      }
      @Override public void no(String why) {
        busy = false;
        String w = why == null ? "err:?" : why;
        Diag.log("bio unlock failed (browser) " + w);
        if (w.startsWith("err")) bumpBioFail();
        if (w.startsWith("stale") || w.startsWith("invalid")) { BioVault.off(act); bumpBioFail(); }
        if (onNo != null) onNo.run();
      }
    });
  }

  /** Take an already-derived vault key (from the fingerprint path) and open the file with it. */
  boolean acceptKey(byte[] k) {
    if (k == null || k.length != 32) { if (k != null) Arrays.fill(k, (byte) 0); return false; }
    try {
      String blob = readBlob();
      if (blob == null) { Arrays.fill(k, (byte) 0); return false; }
      byte[] s = VaultCore.saltOf(blob); int it = VaultCore.iterOf(blob);
      String plain = VaultCore.openWithKey(blob, k);
      if (plain == null) { Arrays.fill(k, (byte) 0); return false; }
      tp.edit().putInt("n", 0).apply();
      wipe();
      key = k; salt = s; iter = it; entries = new JSONObject(plain).getJSONArray("entries");
      openUntil = System.currentTimeMillis() + WINDOW_MS;
      return true;
    } catch (Throwable t) { Arrays.fill(k, (byte) 0); return false; }
  }

  /** True when the vault is locked and a fingerprint could open it. Used for the prompt at app open. */
  boolean bioOpenable() { return !isUnlocked() && BioVault.ready(act); }

  // Status only, scoped to the exact host and entry as recorded by the local browser.
  private JSONObject lastLoginSignal(JSONArray logs, JSONObject entry) throws Exception {
    String host = BrowserActivity.hostOf(entry.optString("url")).trim().toLowerCase(java.util.Locale.ROOT).replaceFirst("^www[.]", "");
    String name = entry.optString("name").trim();
    if (host.isEmpty() || name.isEmpty()) return null;
    for (int i = 0; i < logs.length(); i++) {
      JSONObject row = logs.optJSONObject(i);
      if (row == null) continue;
      String seen = row.optString("h").trim().toLowerCase(java.util.Locale.ROOT).replaceFirst("^www[.]", "");
      if (!host.equals(seen) || !name.equals(row.optString("n").trim())) continue;
      String result = row.optString("r");
      if (LoginLog.LEFT.equals(result)) continue;
      long at = row.optLong("t", 0);
      long age = System.currentTimeMillis() - at;
      if (age < 0 || age > 24L * 3600 * 1000) return null;
      if (LoginLog.OK.equals(result)) return new JSONObject().put("state", "seen_ok").put("at", at);
      if (LoginLog.CODE.equals(result)) return new JSONObject().put("state", "code_needed").put("at", at);
      if (LoginLog.FAIL.equals(result)) return new JSONObject().put("state", "seen_fail").put("at", at);
      return null;
    }
    return null;
  }

  // ---------- reading ----------
  @JavascriptInterface public String list() {
    try {
      if (!isUnlocked()) return "err:locked";
      JSONArray o = new JSONArray();
      JSONArray logs;
      try { logs = new JSONArray(LoginLog.read(act)); } catch (Throwable t) { logs = new JSONArray(); }
      for (int i = 0; i < entries.length(); i++) {
        JSONObject e = entries.getJSONObject(i);
        JSONObject row = new JSONObject().put("id", e.optString("id")).put("name", e.optString("name")).put("url", e.optString("url"))
          .put("user", e.optString("user")).put("totp", e.optString("totp").length() > 0)
          .put("noUser", e.optString("user").isEmpty()).put("noPass", e.optString("pass").isEmpty()).put("deleted", e.optBoolean("deleted", false));
        if (row.optBoolean("noUser") || row.optBoolean("noPass")) {
          JSONObject signal = lastLoginSignal(logs, e);
          if (signal != null) row.put("loginSignal", signal);
        }
        o.put(row);
      }
      return o.toString();
    } catch (Throwable t) { return "err:fail"; }
  }
  @JavascriptInterface public String get(String entryId) {
    try {
      if (!isUnlocked()) return "err:locked";
      int i = find(entries, entryId); if (i < 0) return "err:none";
      return entries.getJSONObject(i).toString();
    } catch (Throwable t) { return "err:fail"; }
  }
  @JavascriptInterface public String totp(String entryId) {
    try {
      if (!isUnlocked()) return "err:locked";
      int i = find(entries, entryId); if (i < 0) return "err:none";
      String s = entries.getJSONObject(i).optString("totp"); if (s.isEmpty()) return "none";
      long now = System.currentTimeMillis() / 1000;
      return new JSONObject().put("code", VaultCore.totp(s, now)).put("remain", 30 - (now % 30)).toString();
    } catch (Throwable t) { return "err:fail"; }
  }

  // ---------- writing ----------
  @JavascriptInterface public String save(String json) {
    try {
      if (!isUnlocked()) return "err:locked";
      JSONObject in = new JSONObject(json);
      String name = in.optString("name").trim(); if (name.isEmpty()) return "err:name";
      String totp; try { totp = VaultCore.normalizeTotp(in.optString("totp")); }
      catch (IllegalArgumentException e) { return "err:totp_" + e.getMessage(); }
      JSONArray next = copyOf(entries);
      String id = in.optString("id"); int i = id.isEmpty() ? -1 : find(next, id);
      if (id.isEmpty()) id = VaultCore.hex(VaultCore.random(8));
      JSONObject e = new JSONObject().put("id", id).put("name", name).put("url", in.optString("url").trim())
        .put("user", in.optString("user")).put("pass", in.optString("pass")).put("totp", totp)
        .put("deleted", false).put("updated", System.currentTimeMillis());
      if (i >= 0) next.put(i, e); else next.put(e);
      return persist(next) ? "ok:" + id : "err:write";
    } catch (Throwable t) { return "err:fail"; }
  }
  /** Soft delete: the entry is flagged, hidden from the main list, and can be restored. */
  @JavascriptInterface public String trash(String entryId, boolean deleted) {
    try {
      if (!isUnlocked()) return "err:locked";
      JSONArray next = copyOf(entries); int i = find(next, entryId); if (i < 0) return "err:none";
      next.getJSONObject(i).put("deleted", deleted).put("updated", System.currentTimeMillis());
      return persist(next) ? "ok" : "err:write";
    } catch (Throwable t) { return "err:fail"; }
  }

  // ---------- copy (the secret goes to the clipboard from here, never through the page) ----------
  @JavascriptInterface public String copy(String entryId, String what) {
    try {
      if (!isUnlocked()) return "err:locked";
      int i = find(entries, entryId); if (i < 0) return "err:none";
      JSONObject e = entries.getJSONObject(i); String v;
      if (what.equals("user")) v = e.optString("user");
      else if (what.equals("pass")) v = e.optString("pass");
      else if (what.equals("code")) v = VaultCore.totp(e.optString("totp"), System.currentTimeMillis() / 1000);
      else return "err:field";
      if (v.isEmpty()) return "err:empty";
      final String val = v; final long tok = ++clipToken;
      ui.post(() -> { try {
        ClipboardManager cm = (ClipboardManager) act.getSystemService(Context.CLIPBOARD_SERVICE);
        ClipData cd = ClipData.newPlainText("v", val);
        PersistableBundle pb = new PersistableBundle(); pb.putBoolean("android.content.extra.IS_SENSITIVE", true);
        cd.getDescription().setExtras(pb);
        cm.setPrimaryClip(cd);
        ui.postDelayed(() -> { try {
          if (tok == clipToken) {
            if (android.os.Build.VERSION.SDK_INT >= 28) cm.clearPrimaryClip(); else cm.setPrimaryClip(ClipData.newPlainText("", ""));
          } } catch (Throwable t) {} }, 30000);
      } catch (Throwable t) {} });
      return "ok";
    } catch (Throwable t) { return "err:fail"; }
  }

  /* 2.6.37: one tap from an account row. The page names only a host; Java finds the entry itself,
     copies the password to the clipboard and opens the login URL. The secret never leaves Java,
     and the page only ever learns one of: ok, locked, nomatch, err. */
  @JavascriptInterface public String copyForHost(String host, String url) {
    try {
      if (!isUnlocked()) return "locked";
      int n = entries.length();
      String[] us = new String[n], ps = new String[n]; boolean[] dl = new boolean[n];
      for (int i = 0; i < n; i++) {
        JSONObject e = entries.getJSONObject(i);
        us[i] = e.optString("url"); ps[i] = e.optString("pass"); dl[i] = e.optBoolean("deleted", false);
      }
      int idx = VaultMatch.pick(host, us, ps, dl);
      if (idx < 0) return "nomatch";
      final JSONObject e = entries.getJSONObject(idx);
      final String val = e.optString("pass");
      if (val.isEmpty()) return "nomatch";
      final long tok = ++clipToken;
      final boolean[] copied = new boolean[]{false};
      final java.util.concurrent.CountDownLatch latch = new java.util.concurrent.CountDownLatch(1);
      ui.post(() -> { try {
        ClipboardManager cm = (ClipboardManager) act.getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm == null) throw new IllegalStateException("no clipboard");
        ClipData cd = ClipData.newPlainText("v", val);
        PersistableBundle pb = new PersistableBundle(); pb.putBoolean("android.content.extra.IS_SENSITIVE", true);
        cd.getDescription().setExtras(pb);
        cm.setPrimaryClip(cd);
        copied[0] = true;
        ui.postDelayed(() -> { try {
          if (tok == clipToken) {
            if (android.os.Build.VERSION.SDK_INT >= 28) cm.clearPrimaryClip(); else cm.setPrimaryClip(ClipData.newPlainText("", ""));
          } } catch (Throwable t) {} }, 30000);
      } catch (Throwable t) { copied[0] = false; } finally { latch.countDown(); } });
      try { latch.await(1500, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (Throwable t) {}
      if (!copied[0]) return "err";
      String target = (url == null ? "" : url.trim());
      if (target.isEmpty()) target = e.optString("url").trim();
      if (target.isEmpty()) return "ok";
      if (!target.matches("(?i)^https?://.*")) target = "https://" + target;
      final String furl = target;
      final String u = e.optString("user"), p = val, nm = e.optString("name"), eid = e.optString("id");
      String fh = BrowserActivity.hostOf(furl).toLowerCase();
      if (blocked(fh)) { openOutside(furl); return "ok"; }
      final boolean[] opened = new boolean[]{false};
      final java.util.concurrent.CountDownLatch l2 = new java.util.concurrent.CountDownLatch(1);
      ui.post(() -> { try {
        Intent it = new Intent(act, BrowserActivity.class);
        it.putExtra(BrowserActivity.EX_URL, furl);
        it.putExtra(BrowserActivity.EX_USER, u);
        it.putExtra(BrowserActivity.EX_PASS, p);
        it.putExtra(BrowserActivity.EX_NAME, nm);
        it.putExtra(BrowserActivity.EX_ID, eid);
        act.startActivity(it);
        opened[0] = true;
      } catch (Throwable t) { try { openOutside(furl); opened[0] = true; } catch (Throwable t2) { opened[0] = false; } }
        finally { l2.countDown(); } });
      try { l2.await(1500, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (Throwable t) {}
      return opened[0] ? "ok" : "err_open";
    } catch (Throwable t) { return "err"; }
  }
  // ---------- backup: always encrypted, always needs the secret again ----------
  @JavascriptInterface public void exportBackup(final String secret, final String pass, final String id) {
    if (busy) { res(id, "err:busy"); return; }
    if (!isUnlocked()) { res(id, "err:locked"); return; }
    if (pass == null || pass.length() < 10) { res(id, "err:passshort"); return; }
    busy = true;
    new Thread(() -> { try {
      byte[] k = VaultCore.deriveKey(secret == null ? "" : secret, salt, iter);
      boolean same = MessageDigest.isEqual(k, key); Arrays.fill(k, (byte) 0);
      if (!same) { res(id, "bad"); return; }
      byte[] s = VaultCore.random(16);
      byte[] bk = VaultCore.deriveKey(pass, s, VaultCore.ITER);
      String blob = VaultCore.seal(new JSONObject().put("entries", entries).toString(), bk, s, VaultCore.ITER);
      Arrays.fill(bk, (byte) 0);
      pendingId = id; pendingBlob = blob; safPending = true;
      ui.post(() -> { try {
        Intent it = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream")
          .putExtra(Intent.EXTRA_TITLE, "empire-vault-" + new java.text.SimpleDateFormat("yyyyMMdd-HHmm", java.util.Locale.US).format(new java.util.Date()) + ".evault");
        act.startActivityForResult(it, REQ_EXPORT);
      } catch (Throwable t) { safPending = false; pendingBlob = null; res(id, "err:picker"); } });
    } catch (Throwable t) { res(id, "err:fail"); } finally { busy = false; } }).start();
  }

  /** 2.6.105: used by MainActivity.Bridge only (no @JavascriptInterface here, so the vault page cannot call it).
   *  Answers 1 / 0 / L (locked) and never a secret. */
  String hasHost(String host) {
    try {
      if (!isUnlocked()) return "L";
      return pickForHost(host) >= 0 ? "1" : "0";
    } catch (Throwable t) { return ""; }
  }
  /** Opens the matching entry in the in-app browser (credentials pushed in, nothing submitted), same as openBrowser. */
  String openForHost(String host) {
    try {
      if (!isUnlocked()) return "locked";
      int i = pickForHost(host); if (i < 0) return "nomatch";
      return openBrowser(entries.getJSONObject(i).optString("id"));
    } catch (Throwable t) { return "err"; }
  }
  private int pickForHost(String host) throws org.json.JSONException {
    int n = entries.length();
    String[] us = new String[n], ps = new String[n]; boolean[] dl = new boolean[n];
    for (int i = 0; i < n; i++) {
      JSONObject e = entries.getJSONObject(i);
      us[i] = e.optString("url"); ps[i] = e.optString("pass"); dl[i] = e.optBoolean("deleted", false);
    }
    return VaultMatch.pick(host, us, ps, dl);
  }
  /* 2.6.119: the in-app browser saves a typed password on the entry that already belongs to the site.
     No @JavascriptInterface: a page, or the vault page, cannot reach these. Nothing here logs a value. */
  private int matchEntry(String pageHost) throws org.json.JSONException {
    String h = VaultMatch.normHost(pageHost); if (h.isEmpty()) return -1;
    for (int i = 0; i < entries.length(); i++) {
      JSONObject e = entries.getJSONObject(i);
      if (e.optBoolean("deleted", false)) continue;
      String eh = VaultMatch.normHost(e.optString("url")); if (eh.isEmpty()) continue;
      if (eh.equals(h) || eh.endsWith("." + h) || h.endsWith("." + eh)) return i;
    }
    return -1;
  }
  /** state: locked | none | same | diff | err. For same/diff also the entry id and name. Never a secret. */
  JSONObject browserCredStatus(String entryId, String pageHost, String pass) {
    JSONObject r = new JSONObject();
    try {
      if (!isUnlocked()) return r.put("state", "locked");
      int i = -1;
      if (entryId != null && !entryId.isEmpty()) {
        i = find(entries, entryId);
        if (i >= 0 && !BrowserActivity.sameHost(VaultMatch.normHost(entries.getJSONObject(i).optString("url")), VaultMatch.normHost(pageHost))) i = -1;
      }
      if (i < 0) i = matchEntry(pageHost);
      if (i < 0) return r.put("state", "none");
      JSONObject e = entries.getJSONObject(i);
      r.put("id", e.optString("id")).put("name", e.optString("name"));
      return r.put("state", pass.equals(e.optString("pass")) ? "same" : "diff");
    } catch (Throwable t) { try { return r.put("state", "err"); } catch (Throwable x) { return r; } }
  }
  /** Updates entry `id` (the previous password is kept inside the same encrypted entry), or makes a new entry when id is empty. */
  String browserCredSave(String id, String host, String user, String pass) {
    try {
      if (!isUnlocked()) return "locked";
      if (pass == null || pass.isEmpty()) return "err";
      JSONArray next = copyOf(entries);
      int i = (id == null || id.isEmpty()) ? -1 : find(next, id);
      long now = System.currentTimeMillis();
      JSONObject e;
      if (i >= 0) {
        e = next.getJSONObject(i);
        String old = e.optString("pass");
        if (!old.isEmpty() && !old.equals(pass)) e.put("prevPass", old).put("prevAt", now);
        e.put("pass", pass);
        if (e.optString("user").isEmpty() && user != null && !user.isEmpty()) e.put("user", user);
        e.put("deleted", false).put("updated", now);
      } else {
        String h = VaultMatch.normHost(host);
        id = VaultCore.hex(VaultCore.random(8));
        e = new JSONObject().put("id", id).put("name", h).put("url", "https://" + h).put("user", user == null ? "" : user)
          .put("pass", pass).put("totp", "").put("deleted", false).put("updated", now);
        next.put(e);
      }
      return persist(next) ? "ok:" + e.optString("id") : "err";
    } catch (Throwable t) { return "err"; }
  }
  /** 2.6.0: open this entry in the in-app browser, credentials pushed in. Nothing is submitted for him. */
  @JavascriptInterface public String openBrowser(String id) {
    try {
      if (!isUnlocked()) return "err:locked";
      int i = find(entries, id); if (i < 0) return "err:none";
      JSONObject e = entries.getJSONObject(i);
      String url = e.optString("url").trim();
      if (url.isEmpty()) return "nourl";
      if (!url.matches("(?i)^https?://.*")) url = "https://" + url;
      final String furl = url;
      String h = BrowserActivity.hostOf(furl).toLowerCase();
      if (blocked(h)) { openOutside(furl); return "blocked"; }
      final String u = e.optString("user"), p = e.optString("pass"), nm = e.optString("name"), eid = e.optString("id");
      ui.post(() -> { try {
        Intent it = new Intent(act, BrowserActivity.class);
        it.putExtra(BrowserActivity.EX_URL, furl);
        it.putExtra(BrowserActivity.EX_USER, u);
        it.putExtra(BrowserActivity.EX_PASS, p);
        it.putExtra(BrowserActivity.EX_NAME, nm);
        it.putExtra(BrowserActivity.EX_ID, eid);
        act.startActivity(it);
      } catch (Throwable t) { openOutside(furl); } });
      return "ok";
    } catch (Throwable t) { return "err:fail"; }
  }
  /** Google and Facebook refuse sign-in from inside an app webview, so the vault never fills those.
   *  2.11.1 (point 22): this no longer decides where the page opens - only whether a password is pushed
   *  into it. The page itself opens in the app's own site browser either way. */
  static boolean blocked(String h) {
    if (h == null || h.isEmpty()) return false;
    String[] b = {"google.com", "youtube.com", "facebook.com", "fb.com", "instagram.com", "messenger.com"};
    for (String d : b) { if (h.equals(d) || h.endsWith("." + d)) return true; }
    return false;
  }
  /** 2.11.1 (point 22): a site the vault will not fill still opens inside the app, not in another one. */
  private void openOutside(String url) {
    ui.post(() -> { try { SiteBrowserActivity.open(act, url); } catch (Throwable t) {} });
  }

  /** secretIfNew is used only when no vault exists yet (restore onto a fresh install); otherwise ignored. */
  @JavascriptInterface public void importBackup(final String pass, final String secretIfNew, final String id) {
    if (busy) { res(id, "err:busy"); return; }
    boolean exists = file.exists() || bak.exists();
    if (exists && !isUnlocked()) { res(id, "err:locked"); return; }
    if (!exists && (secretIfNew == null || secretIfNew.length() < 8)) { res(id, "err:short"); return; }
    if (pass == null || pass.isEmpty()) { res(id, "bad"); return; }
    pendingId = id; pendingPass = pass; pendingSecret = exists ? null : secretIfNew; safPending = true;
    ui.post(() -> { try {
      Intent it = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
      act.startActivityForResult(it, REQ_IMPORT);
    } catch (Throwable t) { safPending = false; clearPending(); res(id, "err:picker"); } });
  }

  /** 2.5.3: names and sites only, from a file he picks. Never overwrites, skips names already present, idempotent. */
  @JavascriptInterface public void importList(final String id) {
    if (busy) { res(id, "err:busy"); return; }
    if (!isUnlocked()) { res(id, "err:locked"); return; }
    pendingId = id; safPending = true;
    ui.post(() -> { try {
      Intent it = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
      act.startActivityForResult(it, REQ_LIST);
    } catch (Throwable t) { safPending = false; res(id, "err:picker"); } });
  }

  private void clearPending() { pendingBlob = null; pendingPass = null; pendingSecret = null; }

  void onResult(final int req, final int resCode, final Intent data) {
    final String id = pendingId; safPending = false;
    if (req != REQ_EXPORT && req != REQ_IMPORT && req != REQ_LIST) return;
    if (id == null) { clearPending(); return; }
    final Uri u = (resCode == Activity.RESULT_OK && data != null) ? data.getData() : null;
    if (u == null) { clearPending(); res(id, "cancel"); return; }
    new Thread(() -> { try {
      if (req == REQ_LIST) {
        String txt;
        try (InputStream in = act.getContentResolver().openInputStream(u)) { txt = new String(readAll(in, 1 << 20), StandardCharsets.UTF_8); }
        JSONObject root = new JSONObject(txt);
        if (!"empire-accounts-list".equals(root.optString("format")) || root.optInt("version") != 1) { res(id, "err:format"); return; }
        JSONArray acc = root.getJSONArray("accounts");
        if (acc.length() > 500) { res(id, "err:format"); return; }
        if (!isUnlocked()) { res(id, "err:locked"); return; }
        JSONArray next = copyOf(entries); int added = 0, skipped = 0;
        java.util.HashSet<String> have = new java.util.HashSet<>();
        for (int j = 0; j < next.length(); j++) have.add(next.getJSONObject(j).optString("name").trim().toLowerCase());
        for (int j = 0; j < acc.length(); j++) {
          JSONObject a = acc.getJSONObject(j); String nm = a.optString("name").trim();
          if (nm.isEmpty()) continue;
          if (have.contains(nm.toLowerCase())) { skipped++; continue; }
          have.add(nm.toLowerCase());
          next.put(new JSONObject().put("id", VaultCore.hex(VaultCore.random(8))).put("name", nm).put("url", a.optString("url").trim())
            .put("user", "").put("pass", "").put("totp", "").put("deleted", false).put("updated", System.currentTimeMillis()));
          added++;
        }
        if (added > 0 && !persist(next)) { res(id, "err:write"); return; }
        res(id, "ok:" + added + ":" + skipped); return;
      }
      if (req == REQ_EXPORT) {
        try (OutputStream o = act.getContentResolver().openOutputStream(u, "wt")) { o.write(pendingBlob.getBytes(StandardCharsets.UTF_8)); o.flush(); }
        clearPending(); res(id, "ok"); return;
      }
      String blob;
      try (InputStream in = act.getContentResolver().openInputStream(u)) { blob = new String(readAll(in, 8 << 20), StandardCharsets.UTF_8); }
      byte[] bs = VaultCore.saltOf(blob); int bi = VaultCore.iterOf(blob);
      byte[] bk = VaultCore.deriveKey(pendingPass, bs, bi);
      String plain = VaultCore.openWithKey(blob, bk); Arrays.fill(bk, (byte) 0);
      if (plain == null) { clearPending(); res(id, "bad"); return; }
      JSONArray inc = new JSONObject(plain).getJSONArray("entries");
      if (key == null) {
        salt = VaultCore.random(16); iter = VaultCore.ITER; key = VaultCore.deriveKey(pendingSecret, salt, iter); entries = new JSONArray();
        openUntil = System.currentTimeMillis() + WINDOW_MS;
      }
      JSONArray next = copyOf(entries); int added = 0, updated = 0;
      for (int j = 0; j < inc.length(); j++) {
        JSONObject e = inc.getJSONObject(j); int i = find(next, e.optString("id"));
        if (i < 0) { next.put(e); added++; }
        else if (e.optLong("updated") > next.getJSONObject(i).optLong("updated")) { next.put(i, e); updated++; }
      }
      boolean ok = persist(next); clearPending();
      if (!ok) { if (!(file.exists() || bak.exists())) wipe(); res(id, "err:write"); return; }
      res(id, "ok:" + added + ":" + updated);
    } catch (Throwable t) { clearPending(); if (!(file.exists() || bak.exists())) wipe(); res(id, "err:fail"); } }).start();
  }
}
