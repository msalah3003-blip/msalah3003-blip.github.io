package com.empire.control;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * 2.5.0: the vault's crypto, with no Android imports so the same class runs under a plain JDK test.
 * AES-256-GCM, key from PBKDF2-HMAC-SHA256 with a random per-vault salt. Only salt, iv, iteration
 * count and ciphertext are ever written. PBKDF2 is done by hand over javax.crypto.Mac because the
 * platform PBKDF2WithHmacSHA256 factory only exists from API 26 and this app supports API 24.
 * Nothing in here logs anything.
 */
final class VaultCore {
  static final int ITER = 600000;
  static final int MIN_ITER = 210000;
  private static final SecureRandom RNG = new SecureRandom();
  private VaultCore() {}

  static byte[] random(int n) { byte[] b = new byte[n]; RNG.nextBytes(b); return b; }

  static byte[] pbkdf2(byte[] pw, byte[] salt, int iter) throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(pw, "HmacSHA256"));
    mac.update(salt); mac.update(new byte[]{0, 0, 0, 1});
    byte[] u = mac.doFinal(); byte[] t = u.clone();
    for (int i = 1; i < iter; i++) {
      u = mac.doFinal(u);
      for (int j = 0; j < t.length; j++) t[j] ^= u[j];
    }
    return t;
  }

  static byte[] utf8(String s) { return s.getBytes(StandardCharsets.UTF_8); }

  /** Key material for a secret + salt. The caller keeps it in memory only and wipes it on lock. */
  static byte[] deriveKey(String secret, byte[] salt, int iter) throws GeneralSecurityException {
    if (iter < MIN_ITER) throw new GeneralSecurityException("iter");
    byte[] pw = utf8(secret);
    try { return pbkdf2(pw, salt, iter); } finally { Arrays.fill(pw, (byte) 0); }
  }

  static String hex(byte[] b) {
    char[] d = "0123456789abcdef".toCharArray(); char[] o = new char[b.length * 2];
    for (int i = 0; i < b.length; i++) { o[2 * i] = d[(b[i] >> 4) & 15]; o[2 * i + 1] = d[b[i] & 15]; }
    return new String(o);
  }
  static byte[] unhex(String s) {
    if (s == null || (s.length() & 1) == 1) throw new IllegalArgumentException("hex");
    byte[] b = new byte[s.length() / 2];
    for (int i = 0; i < b.length; i++) {
      int h = Character.digit(s.charAt(2 * i), 16), l = Character.digit(s.charAt(2 * i + 1), 16);
      if (h < 0 || l < 0) throw new IllegalArgumentException("hex");
      b[i] = (byte) (h * 16 + l);
    }
    return b;
  }

  static byte[] aad(int iter) { return utf8("empire-vault-v1:" + iter); }

  /** Encrypt with an already-derived key and a fresh random IV. */
  static String seal(String plain, byte[] key, byte[] salt, int iter) throws GeneralSecurityException {
    byte[] iv = random(12);
    Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
    c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, iv));
    c.updateAAD(aad(iter));
    byte[] pt = utf8(plain);
    byte[] ct = c.doFinal(pt);
    Arrays.fill(pt, (byte) 0);
    return "{\"v\":1,\"iter\":" + iter + ",\"salt\":\"" + hex(salt) + "\",\"iv\":\"" + hex(iv) + "\",\"ct\":\"" + hex(ct) + "\"}";
  }

  static String field(String blob, String name) {
    Matcher m = Pattern.compile("\"" + name + "\"\\s*:\\s*\"?([0-9A-Za-z]+)").matcher(blob);
    return m.find() ? m.group(1) : null;
  }
  static byte[] saltOf(String blob) { return unhex(field(blob, "salt")); }
  static int iterOf(String blob) { return Integer.parseInt(field(blob, "iter")); }

  /** Decrypt with a derived key. Returns null when the key is wrong or the blob was altered. */
  static String openWithKey(String blob, byte[] key) {
    try {
      byte[] iv = unhex(field(blob, "iv")), ct = unhex(field(blob, "ct"));
      int iter = iterOf(blob);
      Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
      c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, iv));
      c.updateAAD(aad(iter));
      byte[] pt = c.doFinal(ct);
      String s = new String(pt, StandardCharsets.UTF_8);
      Arrays.fill(pt, (byte) 0);
      return s;
    } catch (Throwable t) { return null; }
  }

  // ---------- RFC 4648 base32 and RFC 6238 TOTP (SHA-1, 6 digits, 30 s) ----------
  static byte[] base32(String s) {
    String a = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
    String t = s.toUpperCase().replaceAll("[\\s=-]", "");
    if (t.isEmpty()) throw new IllegalArgumentException("empty");
    byte[] out = new byte[t.length() * 5 / 8];
    int buf = 0, bits = 0, n = 0;
    for (int i = 0; i < t.length(); i++) {
      int v = a.indexOf(t.charAt(i));
      if (v < 0) throw new IllegalArgumentException("char");
      buf = (buf << 5) | v; bits += 5;
      if (bits >= 8) { bits -= 8; if (n < out.length) out[n++] = (byte) ((buf >> bits) & 0xff); }
    }
    if (n < 10) throw new IllegalArgumentException("short");
    return out;
  }

  /** Accepts a bare base32 secret or an otpauth:// link. Returns the normalised secret, or throws. */
  static String normalizeTotp(String in) {
    String s = in == null ? "" : in.trim();
    if (s.isEmpty()) return "";
    if (s.toLowerCase().startsWith("otpauth://")) {
      String q = s.contains("?") ? s.substring(s.indexOf('?') + 1) : "";
      String sec = null;
      for (String kv : q.split("&")) {
        int e = kv.indexOf('='); if (e < 0) continue;
        String k = kv.substring(0, e).toLowerCase(), v = kv.substring(e + 1);
        if (k.equals("secret")) sec = v;
        else if (k.equals("algorithm") && !v.equalsIgnoreCase("SHA1")) throw new IllegalArgumentException("params");
        else if (k.equals("digits") && !v.equals("6")) throw new IllegalArgumentException("params");
        else if (k.equals("period") && !v.equals("30")) throw new IllegalArgumentException("params");
      }
      if (sec == null) throw new IllegalArgumentException("char");
      if (s.toLowerCase().startsWith("otpauth://hotp")) throw new IllegalArgumentException("params");
      s = sec;
    }
    base32(s);
    return s.toUpperCase().replaceAll("[\\s=-]", "");
  }

  static String totp(String b32, long unixSec) throws GeneralSecurityException {
    byte[] key = base32(b32);
    long ctr = unixSec / 30;
    byte[] m = new byte[8];
    for (int i = 7; i >= 0; i--) { m[i] = (byte) (ctr & 0xff); ctr >>= 8; }
    Mac mac = Mac.getInstance("HmacSHA1");
    mac.init(new SecretKeySpec(key, "HmacSHA1"));
    byte[] h = mac.doFinal(m);
    Arrays.fill(key, (byte) 0);
    int o = h[h.length - 1] & 0xf;
    int bin = ((h[o] & 0x7f) << 24) | ((h[o + 1] & 0xff) << 16) | ((h[o + 2] & 0xff) << 8) | (h[o + 3] & 0xff);
    String r = Integer.toString(bin % 1000000);
    while (r.length() < 6) r = "0" + r;
    return r;
  }
}
