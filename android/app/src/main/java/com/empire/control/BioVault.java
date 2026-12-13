package com.empire.control;

import android.app.Activity;
import android.content.Context;
import android.hardware.biometrics.BiometricPrompt;
import android.os.Build;
import android.os.CancellationSignal;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyPermanentlyInvalidatedException;
import android.security.keystore.KeyProperties;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * The fingerprint path into the vault.
 *
 * The vault key is derived from his vault secret (PBKDF2, 600k rounds) and never written anywhere. To open
 * the vault with a fingerprint, that derived key is wrapped by an AES-256 key that lives in the Android
 * keystore with setUserAuthenticationRequired(true): the keystore refuses to decrypt with it until a
 * biometric has just succeeded, in the TEE, for that exact Cipher instance. So a copy of vault.bio is
 * useless without his finger, and a failed or cancelled prompt leaves the vault exactly as locked as before.
 *
 * 2.6.6: two modes, because one Samsung device refused to encrypt under a per-use key at all.
 *   mode "a" (preferred): per-use auth, the app supplies the 12-byte IV, the cipher is bound to the prompt.
 *   mode "b" (fallback): a 30 second auth window, prompt without a CryptoObject, doFinal inside the window.
 * Mode b is weaker and the screen says so in plain Arabic. Mode is recorded next to vault.bio, and the
 * unwrap path reads it back, so the two sides can never disagree about how the blob was written.
 *
 * What it deliberately does not do: it does not store the secret, does not weaken PBKDF2, and does not write
 * the derived key anywhere except encrypted under that keystore key. Turning the feature off deletes the
 * wrapped key, the mode file and the keystore key, so the password is the only way in again.
 */
class BioVault {

  static final String ALIAS = "empire_vault_bio_v1";
  private static final byte[] AAD = "empire-vault-bio-v1".getBytes(java.nio.charset.StandardCharsets.UTF_8);
  private static final int IV = 12;
  private static final SecureRandom RNG = new SecureRandom();

  interface Cb { void ok(byte[] key); void no(String why); }

  /** Short Latin class name: not an explanation for him, a fingerprint for whoever reads the screen. */
  private static String cls(Throwable t) { return t == null ? "?" : t.getClass().getSimpleName(); }

  /**
   * Where the last attempt got to, and what the throwable actually said. The stage is the part the class
   * name cannot tell us: a failure before the prompt and a failure after a successful scan look identical
   * once only the class is printed.
   */
  static volatile String stage = "-";
  private static String msg(Throwable t) {
    String m = t == null ? "" : t.getMessage();
    return m == null ? "" : m.replace('\n', ' ').replace('|', '/');
  }
  private static String top(Throwable t) {
    StackTraceElement[] s = t == null ? null : t.getStackTrace();
    return (s != null && s.length > 0) ? s[0].toString() : "";
  }
  static String err(Throwable t) { return "err:" + cls(t) + "|" + stage + "|" + msg(t) + "|" + top(t); }

  private BioVault() {}

  /** API 28 is where the platform BiometricPrompt exists; below that the vault stays password-only. */
  static boolean supported(Context c) {
    try {
      if (Build.VERSION.SDK_INT < 28) return false;
      android.content.pm.PackageManager pm = c.getPackageManager();
      if (pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_FINGERPRINT)) return true;
      if (Build.VERSION.SDK_INT >= 29 && pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_FACE)) return true;
      if (Build.VERSION.SDK_INT >= 29 && pm.hasSystemFeature(android.content.pm.PackageManager.FEATURE_IRIS)) return true;
      return false;
    } catch (Throwable t) { return false; }
  }

  static File file(Context c) { return new File(c.getFilesDir(), "vault.bio"); }
  private static File modeFile(Context c) { return new File(c.getFilesDir(), "vault.bio.mode"); }

  /** "a" = per-use key with our own IV, "b" = 30 second window. Defaults to a. */
  static String mode(Context c) {
    try {
      if (!modeFile(c).exists()) return "a";
      byte[] b = new byte[(int) modeFile(c).length()];
      try (FileInputStream in = new FileInputStream(modeFile(c))) {
        int off = 0, n;
        while (off < b.length && (n = in.read(b, off, b.length - off)) > 0) off += n;
      }
      String s = new String(b, java.nio.charset.StandardCharsets.UTF_8).trim();
      return s.startsWith("b") ? "b" : "a";
    } catch (Throwable t) { return "a"; }
  }

  private static void setMode(Context c, String m) {
    try (FileOutputStream o = new FileOutputStream(modeFile(c))) {
      o.write(m.getBytes(java.nio.charset.StandardCharsets.UTF_8)); o.flush(); o.getFD().sync();
    } catch (Throwable t) { Diag.log("mode write failed " + cls(t)); }
  }

  /** True when a wrapped key exists and the keystore still holds the key that wraps it. */
  static boolean ready(Context c) {
    try {
      File f = file(c);
      if (!f.exists() || f.length() <= IV) return false;
      KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
      ks.load(null);
      return ks.containsAlias(ALIAS);
    } catch (Throwable t) { return false; }
  }

  /** Off means gone: no wrapped key on disk, no mode file and no keystore key left behind. */
  static void off(Context c) {
    try { file(c).delete(); } catch (Throwable t) {}
    try { modeFile(c).delete(); } catch (Throwable t) {}
    try {
      KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
      ks.load(null);
      if (ks.containsAlias(ALIAS)) ks.deleteEntry(ALIAS);
    } catch (Throwable t) {}
  }

  /** The key's own attributes, one line, so the report says what the keystore actually holds. */
  private static String desc(SecretKey k) {
    try {
      android.security.keystore.KeyInfo ki = java.security.KeyFactory
          .getInstance(k.getAlgorithm(), "AndroidKeyStore").getKeySpec(k, android.security.keystore.KeyInfo.class);
      return "auth=" + ki.isUserAuthenticationRequired()
          + " validity=" + ki.getUserAuthenticationValidityDurationSeconds()
          + " hw=" + ki.isInsideSecureHardware()
          + " size=" + ki.getKeySize();
    } catch (Throwable t) { return "keyinfo unavailable on this device"; }
  }

  /** Mode a: per-use auth, app-supplied IV, cipher bound to the prompt. */
  private static SecretKey keyA(boolean create, boolean mayRebuild) throws Exception {
    KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
    ks.load(null);
    if (ks.containsAlias(ALIAS)) {
      java.security.Key k = ks.getKey(ALIAS, null);
      if (k instanceof SecretKey) {
        // A key left behind by an earlier build cannot be introspected, and it was made with a
        // keystore-chosen IV, which is what mode a exists to avoid. With no wrapped key on disk
        // nothing depends on it, so it is rebuilt from scratch for this mode.
        if (!mayRebuild) return (SecretKey) k;
        Diag.log("key a rebuilt from scratch for mode a");
        ks.deleteEntry(ALIAS);
      }
    }
    if (!create) return null;
    KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(ALIAS,
        KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
      .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
      .setKeySize(256)
      .setRandomizedEncryptionRequired(false)          // we pass our own IV
      .setUserAuthenticationRequired(true)
      .setInvalidatedByBiometricEnrollment(true);
    if (Build.VERSION.SDK_INT >= 30) {
      b.setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG);   // 0 = every use
    } else {
      b.setUserAuthenticationValidityDurationSeconds(-1);                          // -1 = every use
    }
    KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
    kg.init(b.build());
    return kg.generateKey();
  }

  /** Mode b: a 30 second window, no CryptoObject. Weaker, and the screen says so. */
  private static SecretKey keyB(boolean create, boolean mayRebuild) throws Exception {
    KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
    ks.load(null);
    if (ks.containsAlias(ALIAS)) {
      java.security.Key k = ks.getKey(ALIAS, null);
      if (k instanceof SecretKey) {
        if (!mayRebuild) return (SecretKey) k;
        Diag.log("key b rebuilt from scratch for mode b");
        ks.deleteEntry(ALIAS);
      }
    }
    if (!create) return null;
    KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(ALIAS,
        KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
      .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
      .setKeySize(256)
      .setRandomizedEncryptionRequired(true)
      .setUserAuthenticationRequired(true)
      .setInvalidatedByBiometricEnrollment(true);
    if (Build.VERSION.SDK_INT >= 30) {
      b.setUserAuthenticationParameters(30, KeyProperties.AUTH_BIOMETRIC_STRONG);
    } else {
      b.setUserAuthenticationValidityDurationSeconds(30);
    }
    KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
    kg.init(b.build());
    return kg.generateKey();
  }

  /**
   * Wraps the vault key under the keystore key, trying mode a first and falling through to mode b when the
   * keystore itself refuses the encrypt. Cancelling a prompt never falls through: that is his decision, not
   * a failure of the key.
   */
  static void wrap(final Activity a, final byte[] vaultKey, final Cb cb) {
    if (vaultKey == null || vaultKey.length == 0) { cb.no("err"); return; }
    Diag.log("wrap start len=" + vaultKey.length);
    wrapTry(a, vaultKey, false, new Cb() {
      @Override public void ok(byte[] k) { cb.ok(k); }
      @Override public void no(String why) {
        Diag.log("wrap a failed " + why);
        boolean refusal = why != null && (why.startsWith("err") || why.startsWith("stale"));
        if (!refusal || file(a).exists()) { cb.no(why); return; }
        try { off(a); } catch (Throwable t) {}
        Diag.log("wrap trying mode b");
        wrapTry(a, vaultKey, true, new Cb() {
          @Override public void ok(byte[] k) { cb.ok(k); }
          @Override public void no(String why2) {
            Diag.log("wrap b failed " + why2);
            try { off(a); } catch (Throwable t) {}
            cb.no("none");
          }
        });
      }
    });
  }

  private static void wrapTry(final Activity a, final byte[] vaultKey, final boolean timed, final Cb cb) {
    try {
      stage = timed ? "wrapB:key" : "wrapA:key";
      SecretKey sk = timed ? keyB(true, !file(a).exists()) : keyA(true, !file(a).exists());
      Diag.log("wrap " + (timed ? "b" : "a") + " key " + desc(sk));
      if (timed) {
        /* 2.6.102: a key that needs a fresh authentication cannot be initialised before the prompt.
           Android 16 throws UserNotAuthenticatedException from init and the prompt never appears, which is
           the failure logged at 02:50 on the SM-A245F. Prompt first, then init inside the auth window. */
        promptPlain(a, "\u062a\u0634\u063a\u064a\u0644 \u0628\u0635\u0645\u0629 \u0627\u0644\u062e\u0632\u0646\u0629", "\u0627\u0633\u062a\u062e\u062f\u0645 \u0628\u0635\u0645\u062a\u0643 \u0644\u062a\u0641\u0639\u064a\u0644 \u0627\u0644\u0641\u062a\u062d \u0628\u0627\u0644\u0628\u0635\u0645\u0629", new Plain() {
          @Override public void ok() {
            try {
              stage = "wrapB:init";
              Cipher c2 = Cipher.getInstance("AES/GCM/NoPadding");
              c2.init(Cipher.ENCRYPT_MODE, sk);
              c2.updateAAD(AAD);
              stage = "wrapB:final";
              byte[] iv2 = c2.getIV();
              byte[] ct2 = c2.doFinal(vaultKey);
              File f = file(a);
              try (FileOutputStream o = new FileOutputStream(f)) {
                o.write(iv2); o.write(ct2); o.flush(); o.getFD().sync();
              }
              setMode(a, "b");
              stage = "wrapB:ok";
              Diag.log("wrap ok mode b");
              cb.ok(null);
            } catch (Throwable t) { Diag.error(err(t)); cb.no(err(t)); }
          }
          @Override public void no(String why) { cb.no(why); }
        });
        return;
      }
      stage = "wrapA:cipher";
      Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
      final byte[] myIv = new byte[IV];
      RNG.nextBytes(myIv);
      stage = "wrapA:init";
      c.init(Cipher.ENCRYPT_MODE, sk, new GCMParameterSpec(128, myIv));
      stage = "wrapA:aad";
      c.updateAAD(AAD);
      final Done d = new Done() {
        @Override public void ok(Cipher cc) {
          try {
            stage = "wrapA:final";
            byte[] ct = cc.doFinal(vaultKey);
            File f = file(a);
            try (FileOutputStream o = new FileOutputStream(f)) {
              o.write(myIv); o.write(ct); o.flush(); o.getFD().sync();
            }
            setMode(a, "a");
            stage = "wrapA:ok";
            Diag.log("wrap ok mode a");
            cb.ok(null);
          } catch (Throwable t) { Diag.error(err(t)); cb.no(err(t)); }
        }
        @Override public void no(String why) { cb.no(why); }
      };
      prompt(a, c, "\u062a\u0634\u063a\u064a\u0644 \u0628\u0635\u0645\u0629 \u0627\u0644\u062e\u0632\u0646\u0629", "\u0627\u0633\u062a\u062e\u062f\u0645 \u0628\u0635\u0645\u062a\u0643 \u0644\u062a\u0641\u0639\u064a\u0644 \u0627\u0644\u0641\u062a\u062d \u0628\u0627\u0644\u0628\u0635\u0645\u0629", d);
    } catch (KeyPermanentlyInvalidatedException e) {
      Diag.error("wrap invalid"); cb.no("invalid");
    } catch (Throwable t) { Diag.error(err(t)); cb.no(err(t)); }
  }

  /** Unwraps the vault key. Returns bytes only when a biometric actually succeeded. */
  static void unwrap(final Activity a, final Cb cb) {
    unwrap(a, "فتح الخزنة بالبصمة", "استخدم بصمتك، أو اكتب الرقم السري", cb);
  }

  /**
   * The same unwrap, with the prompt's own words supplied by the caller. Used when one prompt has to
   * satisfy two things at once: the app lock and the vault, at launch, rather than asking twice.
   */
  static void unwrap(final Activity a, final String title, final String sub, final Cb cb) {
    final File f = file(a);
    byte[] all;
    try {
      stage = "read:file";
      if (!f.exists()) { cb.no("off"); return; }
      all = new byte[(int) f.length()];
      try (FileInputStream in = new FileInputStream(f)) {
        int off = 0, n;
        while (off < all.length && (n = in.read(all, off, all.length - off)) > 0) off += n;
      }
    } catch (Throwable t) { cb.no(err(t)); return; }
    if (all.length <= IV) { cb.no("off"); return; }
    final byte[] iv = Arrays.copyOfRange(all, 0, IV);
    final byte[] ct = Arrays.copyOfRange(all, IV, all.length);
    final boolean timed = "b".equals(mode(a));
    Diag.log("unwrap start mode " + (timed ? "b" : "a"));
    try {
      stage = "unwrap:key";
      final SecretKey sk = timed ? keyB(false, false) : keyA(false, false);
      if (sk == null) { cb.no("off"); return; }
      if (timed) {
        /* 2.6.102: same ordering fix as the wrap path. The key needs a fresh authentication, so the cipher
           is created and initialised only after the scan succeeds, inside the 30 second window. */
        promptPlain(a, title, sub, new Plain() {
          @Override public void ok() {
            try {
              stage = "unwrapB:init";
              Cipher c2 = Cipher.getInstance("AES/GCM/NoPadding");
              c2.init(Cipher.DECRYPT_MODE, sk, new GCMParameterSpec(128, iv));
              c2.updateAAD(AAD);
              stage = "unwrapB:final";
              byte[] k = c2.doFinal(ct);
              if (k == null || k.length != 32) { cb.no("stale"); return; }
              stage = "unwrap:ok";
              Diag.log("unwrap ok mode b");
              cb.ok(k);
            } catch (javax.crypto.AEADBadTagException bad) {
              /* The blob does not belong to this key: that is a real stale, and re-enrolling is the fix. */
              Diag.error("stale:" + cls(bad) + "|" + stage + "|" + msg(bad) + "|" + top(bad));
              cb.no("stale:" + cls(bad) + "|" + stage + "|" + msg(bad) + "|" + top(bad));
            } catch (Throwable t) {
              /* Anything else, including UserNotAuthenticatedException, is not a stale key. */
              Diag.error(err(t));
              cb.no(err(t));
            }
          }
          @Override public void no(String why) { cb.no(why); }
        });
        return;
      }
      stage = "unwrap:cipher";
      Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
      stage = "unwrap:init";
      c.init(Cipher.DECRYPT_MODE, sk, new GCMParameterSpec(128, iv));
      stage = "unwrap:aad";
      c.updateAAD(AAD);
      final Done d = new Done() {
        @Override public void ok(Cipher cc) {
          try {
            stage = "unwrap:final";
            byte[] k = cc.doFinal(ct);
            if (k == null || k.length != 32) { cb.no("stale"); return; }
            stage = "unwrap:ok";
            Diag.log("unwrap ok");
            cb.ok(k);
          } catch (javax.crypto.AEADBadTagException bad) {
            Diag.error("stale:" + cls(bad) + "|" + stage + "|" + msg(bad) + "|" + top(bad));
            cb.no("stale:" + cls(bad) + "|" + stage + "|" + msg(bad) + "|" + top(bad));
          } catch (Throwable t) {
            Diag.error(err(t));
            cb.no(err(t));
          }
        }
        @Override public void no(String why) { cb.no(why); }
      };
      prompt(a, c, title, sub, d);
    } catch (KeyPermanentlyInvalidatedException e) {
      Diag.error("unwrap invalid"); cb.no("invalid");
    } catch (Throwable t) { Diag.error(err(t)); cb.no(err(t)); }
  }

  private interface Done { void ok(Cipher c); void no(String why); }
  private interface Plain { void ok(); void no(String why); }

  private static BiometricPrompt.Builder builder(Activity a, String title, String sub) {
    BiometricPrompt.Builder bb = new BiometricPrompt.Builder(a)
      .setTitle(title)
      .setSubtitle(sub);
    if (Build.VERSION.SDK_INT >= 30) {
      bb.setAllowedAuthenticators(android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_STRONG);
    }
    return bb;
  }

  /**
   * One prompt, on the UI thread, with the cipher bound to it as a CryptoObject. That binding is what turns
   * a successful scan into an auth token for this exact Cipher operation; without it a per-use key refuses
   * doFinal however well the finger matched.
   */
  private static void prompt(final Activity a, final Cipher c, String title, String sub, final Done d) {
    a.runOnUiThread(() -> {
      try {
        BiometricPrompt bp = builder(a, title, sub)
          .setNegativeButton("استخدام الرقم السري", a.getMainExecutor(), (dialog, which) -> d.no("cancel"))
          .build();
        final BiometricPrompt.CryptoObject co = new BiometricPrompt.CryptoObject(c);
        stage = "prompt:shown"; Diag.log("prompt shown");
        bp.authenticate(co, new CancellationSignal(), a.getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
          @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
            stage = "prompt:authed"; Diag.log("prompt authed");
            Cipher got = (r != null && r.getCryptoObject() != null && r.getCryptoObject().getCipher() != null)
                ? r.getCryptoObject().getCipher() : c;
            d.ok(got);
          }
          @Override public void onAuthenticationError(int code, CharSequence msg) {
            stage = "prompt:error" + code; Diag.log("prompt error " + code);
            if (code == 11 || code == 12 || code == 14 || code == 15) d.no("nobio");
            else if (code == 13) d.no("cancel");           // negative button
            else if (code == 10) d.no("lockout");          // too many attempts
            else d.no("cancel");
          }
          @Override public void onAuthenticationFailed() { /* stay on the prompt: a single miss is not a decision */ }
        });
      } catch (Throwable t) { d.no(err(t)); }
    });
  }

  /** Mode b: a plain prompt, no CryptoObject, then the cipher is used inside the auth window. */
  private static void promptPlain(final Activity a, String title, String sub, final Plain d) {
    a.runOnUiThread(() -> {
      try {
        BiometricPrompt bp = builder(a, title, sub)
          .setNegativeButton("استخدام الرقم السري", a.getMainExecutor(), (dialog, which) -> d.no("cancel"))
          .build();
        stage = "promptB:shown"; Diag.log("promptB shown");
        bp.authenticate(new CancellationSignal(), a.getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
          @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
            stage = "promptB:authed"; Diag.log("promptB authed");
            d.ok();
          }
          @Override public void onAuthenticationError(int code, CharSequence msg) {
            stage = "promptB:error" + code; Diag.log("promptB error " + code);
            if (code == 11 || code == 12 || code == 14 || code == 15) d.no("nobio");
            else if (code == 13) d.no("cancel");
            else if (code == 10) d.no("lockout");
            else d.no("cancel");
          }
          @Override public void onAuthenticationFailed() { }
        });
      } catch (Throwable t) { d.no(err(t)); }
    });
  }

  static String diag(Context c) { return Diag.report(c); }
}
