package com.empire.control;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * 2.6.119: the sign-in log of the in-app browser. A row is a time, a host, an entry name and one of four
 * results. It never holds a password, a username or a page address beyond the host: only what a person needs
 * to read the history. The result is the app's own reading of the page after a sign-in attempt, not a
 * confirmation from the site, and the screen says so.
 */
final class LoginLog {
  static final String OK = "نجح", FAIL = "فشل", CODE = "طلب كود", LEFT = "خرج";
  private static final int MAX = 300;
  private LoginLog() {}
  private static SharedPreferences sp(Context c) { return c.getSharedPreferences("login_log", Context.MODE_PRIVATE); }

  static synchronized void add(Context c, String host, String name, String result) {
    try {
      JSONArray a = new JSONArray(sp(c).getString("j", "[]"));
      JSONObject o = new JSONObject().put("t", System.currentTimeMillis()).put("h", host == null ? "" : host)
        .put("n", name == null ? "" : name).put("r", result);
      JSONArray n = new JSONArray(); n.put(o);
      for (int i = 0; i < a.length() && n.length() < MAX; i++) n.put(a.get(i));
      sp(c).edit().putString("j", n.toString()).apply();
    } catch (Throwable t) {}
  }
  static synchronized String read(Context c) { try { return sp(c).getString("j", "[]"); } catch (Throwable t) { return "[]"; } }
  static synchronized void clear(Context c) { try { sp(c).edit().remove("j").apply(); } catch (Throwable t) {} }
}
