package com.empire.control;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.IBinder;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.TextView;

/**
 * 2.11.0 - point 2: the assistant bubble OUTSIDE the app.
 *
 * The in-page bubble (index.html .fab) only exists while the app is on screen. This is the other one:
 * a window the system draws over whatever is in front, from a foreground service, so it survives the
 * app being backgrounded or closed. Tapping it opens the app with the assistant sheet open; the small
 * x closes the bubble and remembers that it is off.
 *
 * Permission: SYSTEM_ALERT_WINDOW is a per-app grant the user gives in Settings, never a runtime
 * dialog. Without it this service removes itself and turns the preference off rather than sitting in
 * the notification shade pretending to work. BubbleSetupActivity is the screen that asks for it.
 *
 * Failure is stated, never silent: if the window cannot be added the service stops and the
 * notification is cancelled, so "no bubble on screen" is never a mystery.
 */
public class BubbleService extends Service {

  static final String CH = "empire_bubble";
  static final int NID = 4202;
  static final String PREF_ON = "bubble_on", PREF_X = "bubble_x", PREF_Y = "bubble_y";

  private static volatile boolean live = false;

  private WindowManager wm;
  private FrameLayout box;
  private WindowManager.LayoutParams lp;
  private SharedPreferences prefs;

  /** The grant, not the preference, decides whether a bubble can exist. */
  static boolean canDraw(Context c) {
    try { return Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(c); } catch (Throwable t) { return false; }
  }

  static boolean live() { return live; }

  static void start(Context c) {
    try {
      Intent i = new Intent(c, BubbleService.class);
      if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    } catch (Throwable t) { /* the caller reports the state it can see */ }
  }

  static void stop(Context c) {
    try { c.stopService(new Intent(c, BubbleService.class)); } catch (Throwable t) {}
  }

  @Override public IBinder onBind(Intent i) { return null; }

  @Override public void onCreate() {
    super.onCreate();
    prefs = getSharedPreferences("empire", MODE_PRIVATE);
    startForegroundNow();
    /* The preference is the owner's wish, not a report of the grant: a missing grant must not erase it,
       or the bubble never comes back after the grant is given. The state the screens show is read from
       canDraw() and live(), never from this flag alone. */
    boolean granted = canDraw(this);
    android.util.Log.i("BubbleService", "start: canDraw=" + granted + " prefOn=" + prefs.getBoolean(PREF_ON, false));
    if (!granted) { stopSelf(); return; }
    wm = (WindowManager) getSystemService(WINDOW_SERVICE);
    if (wm == null) { stopSelf(); return; }
    try {
      show();
      live = true;
      android.util.Log.i("BubbleService", "window added at " + lp.x + "," + lp.y + " size " + lp.width);
    } catch (Throwable t) {
      android.util.Log.e("BubbleService", "addView failed: " + t);
      stopSelf();
    }
  }

  @Override public int onStartCommand(Intent i, int flags, int startId) { return START_STICKY; }

  @Override public void onDestroy() {
    live = false;
    try { if (wm != null && box != null) wm.removeView(box); } catch (Throwable t) {}
    box = null;
    try { stopForeground(true); } catch (Throwable t) {}
    super.onDestroy();
  }

  private void startForegroundNow() {
    NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
    if (nm == null) return;
    Notification.Builder b;
    if (Build.VERSION.SDK_INT >= 26) {
      NotificationChannel ch = new NotificationChannel(CH, "فقاعة المساعد", NotificationManager.IMPORTANCE_LOW);
      ch.setDescription("الفقاعة اللي بتفضل معاك بره التطبيق");
      ch.setShowBadge(false);
      nm.createNotificationChannel(ch);
      b = new Notification.Builder(this, CH);
    } else {
      b = new Notification.Builder(this);
    }
    Intent open = new Intent(this, MainActivity.class);
    open.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
    open.putExtra("openAs", 1);
    int pif = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
                                         : PendingIntent.FLAG_UPDATE_CURRENT;
    PendingIntent pi = PendingIntent.getActivity(this, 0, open, pif);
    b.setSmallIcon(R.mipmap.ic_launcher)
     .setContentTitle("فقاعة المساعد شغالة")
     .setContentText("دوس الفقاعة تفتح المساعد. علامة × على الفقاعة بتقفلها.")
     .setOngoing(true)
     .setContentIntent(pi);
    Notification n = b.build();
    try {
      if (Build.VERSION.SDK_INT >= 34) startForeground(NID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
      else startForeground(NID, n);
    } catch (Throwable t) {
      /* Android 12+ refuses a foreground start from the background; the activity start path is the
         one that counts, and the caller reads live() to see whether a bubble actually exists. */
      try { stopSelf(); } catch (Throwable t2) {}
    }
  }

  private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + .5f); }

  private void show() {
    final int d = dp(44);

    box = new FrameLayout(this);
    box.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
    GradientDrawable bg = new GradientDrawable();
    bg.setShape(GradientDrawable.OVAL);
    bg.setColor(Color.parseColor("#141a2e"));
    bg.setStroke(dp(1), Color.parseColor("#4a5f92"));
    box.setBackground(bg);
    box.setElevation(dp(4));

    ImageView icon = new ImageView(this);
    icon.setImageResource(R.mipmap.ic_launcher);
    FrameLayout.LayoutParams ip = new FrameLayout.LayoutParams(dp(24), dp(24), Gravity.CENTER);
    box.addView(icon, ip);

    TextView x = new TextView(this);
    x.setText("×");
    x.setTextColor(Color.WHITE);
    x.setTextSize(12);
    x.setGravity(Gravity.CENTER);
    GradientDrawable xb = new GradientDrawable();
    xb.setShape(GradientDrawable.OVAL);
    xb.setColor(Color.parseColor("#b03030"));
    x.setBackground(xb);
    FrameLayout.LayoutParams xp = new FrameLayout.LayoutParams(dp(16), dp(16), Gravity.TOP | Gravity.START);
    box.addView(x, xp);
    x.setOnClickListener(v -> {
      prefs.edit().putBoolean(PREF_ON, false).apply();
      stopSelf();
    });

    int type = Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                                           : WindowManager.LayoutParams.TYPE_PHONE;
    lp = new WindowManager.LayoutParams(d, d, type,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
        PixelFormat.TRANSLUCENT);
    lp.gravity = Gravity.TOP | Gravity.START;

    int sw = getResources().getDisplayMetrics().widthPixels;
    int sh = getResources().getDisplayMetrics().heightPixels;
    lp.x = prefs.getInt(PREF_X, -1);
    lp.y = prefs.getInt(PREF_Y, -1);
    if (lp.x < 0) lp.x = sw - d - dp(12);
    if (lp.y < 0) lp.y = sh - d - dp(200);
    clamp(sw, sh, d);

    box.setOnTouchListener(new View.OnTouchListener() {
      float dx0, dy0; int x0, y0; boolean moved; long t0;
      @Override public boolean onTouch(View v, MotionEvent e) {
        switch (e.getActionMasked()) {
          case MotionEvent.ACTION_DOWN:
            dx0 = e.getRawX(); dy0 = e.getRawY(); x0 = lp.x; y0 = lp.y;
            moved = false; t0 = System.currentTimeMillis();
            return true;
          case MotionEvent.ACTION_MOVE: {
            int nx = x0 + (int) (e.getRawX() - dx0), ny = y0 + (int) (e.getRawY() - dy0);
            if (Math.abs(e.getRawX() - dx0) > dp(6) || Math.abs(e.getRawY() - dy0) > dp(6)) moved = true;
            if (!moved) return true;
            lp.x = nx; lp.y = ny;
            clamp(getResources().getDisplayMetrics().widthPixels, getResources().getDisplayMetrics().heightPixels, d);
            try { wm.updateViewLayout(box, lp); } catch (Throwable t) {}
            return true;
          }
          case MotionEvent.ACTION_UP:
            if (!moved && System.currentTimeMillis() - t0 < 600) openAssistant();
            else prefs.edit().putInt(PREF_X, lp.x).putInt(PREF_Y, lp.y).apply();
            return true;
          case MotionEvent.ACTION_CANCEL:
            if (moved) prefs.edit().putInt(PREF_X, lp.x).putInt(PREF_Y, lp.y).apply();
            return true;
        }
        return false;
      }
    });

    wm.addView(box, lp);
  }

  /* 2.11.18: النطاق الآمن. الفقاعة ما تقفش فوق شريط الحالة/عنوان الشاشة (فوق) ولا فوق شريط التابات
     (تحت). اللمس الحر جوه النطاق، والباقي مقفول — بدل ما تفضل تغطي حاجة المستخدم محتاجها. */
  private int topSafe() { return dp(56); }
  private int bottomSafe() { return dp(72); }
  private void clamp(int sw, int sh, int d) {
    int ty = topSafe(), by = sh - d - bottomSafe();
    if (by < ty) by = ty;
    if (lp.x < 0) lp.x = 0;
    if (lp.y < ty) lp.y = ty;
    if (lp.x > sw - d) lp.x = sw - d;
    if (lp.y > by) lp.y = by;
  }

  /** One tap opens the assistant, not just the app: the extra is read by MainActivity. */
  private void openAssistant() {
    try {
      Intent i = new Intent(this, MainActivity.class);
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
      i.putExtra("openAs", 1);
      startActivity(i);
    } catch (Throwable t) {}
  }
}
