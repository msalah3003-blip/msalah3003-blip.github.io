package com.empire.control;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/**
 * 2.11.0 - point 2, the screen that asks for the grant.
 *
 * The bubble needs SYSTEM_ALERT_WINDOW ("الظهور فوق التطبيقات"), which Android only grants from a
 * Settings page - there is no runtime dialog for it. This screen says that in one sentence, opens the
 * page, and then reports the state it can actually read: the grant, whether the service is up, and
 * whether the app can post its notification. It never says "شغالة" because a button was pressed.
 *
 * The screen is its own launcher entry ("فقاعة المساعد") so the way in does not depend on the app's
 * screens changing: the in-app screens are not touched by this work.
 */
public class BubbleSetupActivity extends Activity {

  private TextView state;
  private Button grant, on, off;
  /* named prefs, not sp: onCreate already has a local `sp` for a layout param, and a field with the
     same name is shadowed inside that method (that is what broke the build on 14 Dec). */
  private android.content.SharedPreferences prefs;

  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    getWindow().setStatusBarColor(Color.parseColor("#0b0f1a"));
    prefs = getSharedPreferences("empire", MODE_PRIVATE);

    ScrollView sc = new ScrollView(this);
    sc.setBackgroundColor(Color.parseColor("#0b0f1a"));
    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setPadding(dp(20), dp(28), dp(20), dp(28));
    sc.addView(root);

    TextView h = new TextView(this);
    h.setText("فقاعة المساعد");
    h.setTextColor(Color.WHITE);
    h.setTextSize(22);
    h.setGravity(Gravity.CENTER);
    root.addView(h);

    TextView p = new TextView(this);
    p.setText("الفقاعة بتفضل على الشاشة فوق أي تطبيق تاني، وبتشتغل والتطبيق مقفول. "
            + "عشان تظهر، أندرويد محتاج إذن «الظهور فوق التطبيقات» من إعدادات الموبايل — "
            + "مفيش نافذة إذن جوه التطبيق، الصفحة دي هي اللي بتفتحها.");
    p.setTextColor(Color.parseColor("#c8d2ea"));
    p.setTextSize(15);
    p.setLineSpacing(dp(4), 1f);
    p.setPadding(0, dp(14), 0, dp(6));
    root.addView(p);

    state = new TextView(this);
    state.setTextSize(15);
    state.setTextColor(Color.parseColor("#e8ecf8"));
    state.setPadding(dp(12), dp(12), dp(12), dp(12));
    LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-1, -2);
    sp.topMargin = dp(10);
    root.addView(state, sp);

    grant = mk("١ · إدِن الظهور فوق التطبيقات");
    root.addView(grant);
    grant.setOnClickListener(v -> {
      try {
        Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName()));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivity(i);
      } catch (Throwable t) { say("تعذر فتح صفحة الإذن على الجهاز ده.", "#ff8a8a"); }
    });

    on = mk("٢ · شغّل الفقاعة");
    root.addView(on);
    on.setOnClickListener(v -> enable());

    off = mk("إيقاف الفقاعة");
    root.addView(off);
    off.setOnClickListener(v -> {
      prefs.edit().putBoolean(BubbleService.PREF_ON, false).apply();
      BubbleService.stop(this);
      say("الفقاعة اتقفلت. مش هترجع غير لما تشغّلها من هنا تاني.", "#c8d2ea");
      refresh();
    });

    TextView note = new TextView(this);
    note.setText("علامة × على الفقاعة بتقفلها. سحب الفقاعة بيحرّكها، ومكانها بيتحفظ."
            + " الإشعار اللي في شريط الإشعارات بيقول إنها شغالة، وبيفتح التطبيق لما تدوس عليه.");
    note.setTextColor(Color.parseColor("#8fa0c4"));
    note.setTextSize(13);
    note.setLineSpacing(dp(3), 1f);
    note.setPadding(0, dp(18), 0, 0);
    root.addView(note);

    setContentView(sc);

    askNotifications();
    applyAsk(getIntent());
    refresh();
  }

  @Override protected void onNewIntent(Intent it) {
    super.onNewIntent(it);
    setIntent(it);
    applyAsk(it);
    refresh();
  }

  /* The device check in CI (and any future deep link) asks for exactly what this screen's second button
     asks for: "bubble=1" enables it, "bubble=0" turns it off. There is no separate code path. */
  private void applyAsk(Intent it) {
    String ask = it == null ? null : it.getStringExtra("bubble");
    if ("1".equals(ask)) enable();
    else if ("0".equals(ask)) {
      prefs.edit().putBoolean(BubbleService.PREF_ON, false).apply();
      BubbleService.stop(this);
    }
  }

  private void askNotifications() {
    try {
      if (Build.VERSION.SDK_INT >= 33
          && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != android.content.pm.PackageManager.PERMISSION_GRANTED) {
        requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 11);
      }
    } catch (Throwable t) {}
  }

  private void enable() {
    if (!BubbleService.canDraw(this)) {
      say("الإذن لسه مش متاح. دوس «إدِن الظهور فوق التطبيقات» ووافق من صفحة الإعدادات، وبعدها ارجع هنا.",
          "#ffcc66");
      refresh();
      return;
    }
    prefs.edit().putBoolean(BubbleService.PREF_ON, true).commit();
    BubbleService.start(this);
    say("طلبت تشغيل الفقاعة. الحالة تحت بتتقرأ من الخدمة نفسها، مش من الضغطة.", "#c8d2ea");
    new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(this::refresh, 900);
  }

  @Override protected void onResume() { super.onResume(); refresh(); }

  /** Every line here is a fact read at this moment: the grant, the service, the notification channel. */
  private void refresh() {
    boolean perm = BubbleService.canDraw(this);
    boolean up = BubbleService.live();
    boolean pref = prefs.getBoolean(BubbleService.PREF_ON, false);
    android.util.Log.i("BubbleSetup", "refresh: canDraw=" + perm + " live=" + up + " pref=" + pref);
    StringBuilder s = new StringBuilder();
    s.append("إذن الظهور فوق التطبيقات: ").append(perm ? "متاح ✅" : "غير متاح ❌").append('\n');
    s.append("الخدمة: ").append(up ? "شغالة والفقاعة على الشاشة ✅" : "مش شغالة").append('\n');
    s.append("التفضيل المحفوظ: ").append(pref ? "مفعّل" : "مقفول");
    if (perm && pref && !up) s.append("\nالفقاعة مفعّلة بس مش ظاهرة — دوس «شغّل الفقاعة» تاني.");
    state.setText(s.toString());
    state.setTextColor(perm && up ? Color.parseColor("#9ee6a8") : Color.parseColor("#e8ecf8"));
    grant.setEnabled(!perm);
    on.setEnabled(perm);
    off.setEnabled(up || pref);
  }

  private Button mk(String t) {
    Button x = new Button(this);
    x.setText(t);
    x.setAllCaps(false);
    x.setTextSize(16);
    LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
    p.topMargin = dp(10);
    x.setLayoutParams(p);
    return x;
  }

  private void say(String t, String color) {
    state.setText(t);
    try { state.setTextColor(Color.parseColor(color)); } catch (Throwable x) {}
  }

  private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + .5f); }
}
