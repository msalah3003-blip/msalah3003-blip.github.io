package com.empire.control;

/** 2.6.37: the host decision for the one-tap copy, kept free of Android so it can be run and
 *  tested on a plain JVM. No secret ever passes through here - it only answers which entry, if any,
 *  belongs to a host. */
final class VaultMatch {
  static String normHost(String h) {
    if (h == null) return "";
    String s = h.trim().toLowerCase();
    int p = s.indexOf("://");
    if (p >= 0) s = s.substring(p + 3);
    int at = s.indexOf('@');
    if (at >= 0) s = s.substring(at + 1);
    int slash = s.indexOf('/');
    if (slash >= 0) s = s.substring(0, slash);
    int colon = s.indexOf(':');
    if (colon >= 0) s = s.substring(0, colon);
    if (s.startsWith("www.")) s = s.substring(4);
    return s;
  }

  /** Returns the index of the first usable entry for this host, or -1. Deleted entries and entries
   *  with no password are skipped, never treated as a match. */
  static int pick(String host, String[] urls, String[] passes, boolean[] deleted) {
    String h = normHost(host);
    if (h.isEmpty() || urls == null) return -1;
    for (int i = 0; i < urls.length; i++) {
      if (deleted != null && i < deleted.length && deleted[i]) continue;
      if (passes != null && i < passes.length && (passes[i] == null || passes[i].isEmpty())) continue;
      String eh = normHost(urls[i]);
      if (eh.isEmpty()) continue;
      if (eh.equals(h) || eh.endsWith("." + h) || h.endsWith("." + eh)) return i;
    }
    return -1;
  }
}
