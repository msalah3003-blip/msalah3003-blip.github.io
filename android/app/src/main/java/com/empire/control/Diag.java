package com.empire.control;

import android.content.Context;
import android.os.Build;
import android.security.keystore.KeyInfo;

import java.io.File;
import java.security.KeyFactory;
import java.security.KeyStore;
import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Date;
import java.util.Locale;

/**
 * 2.6.5: the error report he can send himself.
 *
 * Everything here is device and key metadata plus a short ring of log lines the app writes as it goes.
 * It never carries the vault key, a password, an entry, or any part of vault.bin: the log only records
 * which step ran and which step failed, and the report reads metadata, not secrets.
 */
final class Diag {

  private static final int MAX = 60;
  private static final ArrayDeque<String> LOG = new ArrayDeque<>();
  private static final SimpleDateFormat TS = new SimpleDateFormat("HH:mm:ss", Locale.US);
  private static String lastError = "-";

  private Diag() {}

  static synchronized void log(String s) {
    try {
      LOG.addLast(TS.format(new Date()) + " " + s);
      while (LOG.size() > MAX) LOG.removeFirst();
    } catch (Throwable t) {}
  }

  static synchronized void error(String s) {
    lastError = (s == null || s.isEmpty()) ? "-" : s;
    log("ERR " + lastError);
  }

  private static synchronized String tail(int n) {
    StringBuilder b = new StringBuilder();
    int skip = Math.max(0, LOG.size() - n);
    int i = 0;
    for (String s : LOG) {
      if (i++ >= skip) b.append(s).append('\n');
    }
    return b.toString();
  }

  static String version(Context c) {
    try {
      android.content.pm.PackageInfo pi = c.getPackageManager().getPackageInfo(c.getPackageName(), 0);
      long vc = Build.VERSION.SDK_INT >= 28 ? pi.getLongVersionCode() : pi.versionCode;
      return pi.versionName + " (" + vc + ")";
    } catch (Throwable t) { return "?"; }
  }

  /** The whole report, as plain text. Nothing secret goes in here. */
  /** Key attributes straight off the key itself; the KeyFactory route does not serve AES on API 36. */
  static KeyInfo keyInfo(java.security.Key k) {
    try {
      return KeyFactory.getInstance(k.getAlgorithm(), "AndroidKeyStore").getKeySpec(k, KeyInfo.class);
    } catch (Throwable t) { return null; }
  }

  static String report(Context c) {
    StringBuilder b = new StringBuilder();
    b.append("One World Explained ").append(version(c)).append('\n');
    b.append("android ").append(Build.VERSION.RELEASE).append(" api ").append(Build.VERSION.SDK_INT)
      .append(' ').append(Build.MANUFACTURER).append(' ').append(Build.MODEL).append('\n');

    File f = BioVault.file(c);
    b.append("vault.bio: ").append(f.exists() ? (f.length() + " bytes") : "none").append('\n');

    try {
      KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
      ks.load(null);
      if (!ks.containsAlias(BioVault.ALIAS)) {
        b.append("key: no alias\n");
      } else {
        java.security.Key k = ks.getKey(BioVault.ALIAS, null);
        b.append("key: ").append(k == null ? "null" : k.getAlgorithm()).append('\n');
        try {
          KeyInfo ki = keyInfo(k);
          if (ki == null) throw new IllegalStateException("no key info");
          b.append("authRequired=").append(ki.isUserAuthenticationRequired())
            .append(" validity=").append(ki.getUserAuthenticationValidityDurationSeconds())
            .append(" hw=").append(ki.isInsideSecureHardware())
            .append(" size=").append(ki.getKeySize()).append('\n');
          b.append("modes=").append(Arrays.toString(ki.getBlockModes()))
            .append(" pad=").append(Arrays.toString(ki.getEncryptionPaddings()))
            .append(" digests=").append(Arrays.toString(ki.getDigests())).append('\n');
        } catch (Throwable t) {
          // Not an exception line: on some devices these attributes simply cannot be read, and the report
          // should say that in words rather than print a stack class at him.
          b.append("keyinfo unavailable on this device\n");
        }
      }
    } catch (Throwable t) {
      b.append("keystore ").append(t.getClass().getSimpleName()).append(' ').append(msg(t)).append('\n');
    }

    try {
      if (Build.VERSION.SDK_INT >= 29) {
        android.hardware.biometrics.BiometricManager bm =
            (android.hardware.biometrics.BiometricManager) c.getSystemService(Context.BIOMETRIC_SERVICE);
        if (bm != null) {
          b.append("strong=").append(bm.canAuthenticate(android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_STRONG))
            .append(" weak=").append(bm.canAuthenticate(android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_WEAK))
            .append(" (0 = available)\n");
        }
      } else {
        android.hardware.fingerprint.FingerprintManager fm =
            (android.hardware.fingerprint.FingerprintManager) c.getSystemService(Context.FINGERPRINT_SERVICE);
        if (fm != null) {
          b.append("fingerprint hw=").append(fm.isHardwareDetected())
            .append(" enrolled=").append(fm.hasEnrolledFingerprints()).append('\n');
        }
      }
    } catch (Throwable t) {
      b.append("biometric ").append(t.getClass().getSimpleName()).append(' ').append(msg(t)).append('\n');
    }

    b.append("lastStage=").append(BioVault.stage).append('\n');
    b.append("lastError=").append(lastErrorOf()).append('\n');
    b.append("--- log ---\n").append(tail(20));
    return b.toString();
  }

  private static synchronized String lastErrorOf() { return lastError; }

  private static String msg(Throwable t) {
    String m = t == null ? "" : t.getMessage();
    return m == null ? "" : m.replace('\n', ' ');
  }
}
