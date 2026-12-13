package com.empire.control;

import android.content.Context;
import android.os.Build;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * 2.6.129: encrypted on-device store for the Gmail OAuth token only (its own keystore key and file,
 * separate from DeviceStore so nothing existing is touched).
 *
 * The AES-256-GCM key lives in the Android keystore and is never exportable. On API 28+ it is
 * flagged setUnlockedDeviceRequired, so the file cannot be decrypted while the phone is locked,
 * even by someone who copies it off the device. Losing the keystore key (uninstall, factory
 * reset, keystore reset) makes the file unreadable, which is the intended outcome.
 */
public class OAuthStore {
  private static final String ALIAS = "empire_oauth_v1";
  private static final String NAME = "oauth.bin";
  private final Context ctx;

  public OAuthStore(Context c) { ctx = c; }

  private SecretKey key() throws Exception {
    KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
    ks.load(null);
    if (ks.containsAlias(ALIAS)) {
      java.security.Key k = ks.getKey(ALIAS, null);
      if (k instanceof SecretKey) return (SecretKey) k;
    }
    KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
    KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(ALIAS,
        KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
      .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
      .setKeySize(256)
      .setRandomizedEncryptionRequired(true);
    if (Build.VERSION.SDK_INT >= 28) b.setUnlockedDeviceRequired(true);
    kg.init(b.build());
    return kg.generateKey();
  }

  private File file() { return new File(ctx.getFilesDir(), NAME); }

  public synchronized boolean has() { return file().exists() && file().length() > 0; }

  /** 2.6.27: true when the file is there but the keystore would not open it on the last read. */
  private volatile boolean unreadable = false;
  public boolean unreadable() { return unreadable; }

  public synchronized String read() {
    if (!has()) return "";
    try {
      String v = readOnce();
      unreadable = false;
      return v;
    } catch (Throwable first) {
      /* One retry: a key created with setUnlockedDeviceRequired can refuse for a moment right after the
         device comes back, and a single refusal must not read as "this phone has no account". */
      try { Thread.sleep(150); } catch (Throwable t) {}
      try {
        String v = readOnce();
        unreadable = false;
        return v;
      } catch (Throwable t2) {
        unreadable = true;
        return "";
      }
    }
  }

  private String readOnce() throws Exception {
    FileInputStream in = new FileInputStream(file());
      byte[] all = new byte[(int) file().length()];
      int off = 0, n;
      while (off < all.length && (n = in.read(all, off, all.length - off)) > 0) off += n;
      in.close();
      if (all.length < 13) return "";
      byte[] iv = new byte[12];
      System.arraycopy(all, 0, iv, 0, 12);
      Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
      c.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, iv));
      byte[] pt = c.doFinal(all, 12, all.length - 12);
    return new String(pt, "UTF-8");
  }

  public synchronized boolean write(String json) {
    try {
      Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
      c.init(Cipher.ENCRYPT_MODE, key());
      byte[] iv = c.getIV();
      byte[] ct = c.doFinal(json.getBytes("UTF-8"));
      FileOutputStream out = new FileOutputStream(file());
      out.write(iv); out.write(ct); out.flush(); out.close();
      return true;
    } catch (Throwable t) { return false; }
  }

  public synchronized void wipe() {
    try { file().delete(); } catch (Throwable t) {}
  }
}
