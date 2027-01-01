package com.empire.control;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;

/** 2.7.1: the camera app needs a content:// target to write into, so an <input type=file capture> can return a real
 *  image instead of a thumbnail. Files live in cacheDir/cap and are never exported beyond a per-URI grant. */
public class CapProvider extends ContentProvider {
  /* 2.11.0: the authority is the package name, not a literal, so a second installed build cannot
     collide with this one on the same device. */
  private static String AUTH = "com.empire.control.cap";

  static Uri uriFor(File f) { return Uri.parse("content://" + AUTH + "/" + f.getName()); }

  static File dir(android.content.Context c) {
    File d = new File(c.getCacheDir(), "cap");
    if (!d.exists()) d.mkdirs();
    return d;
  }

  private File fileFor(Uri u) {
    String n = u == null ? null : u.getLastPathSegment();
    if (n == null || n.contains("/") || n.contains("..")) return null;
    return new File(dir(getContext()), n);
  }

  @Override public boolean onCreate() {
    try { AUTH = getContext().getPackageName() + ".cap"; } catch (Throwable t) {}
    return true;
  }

  @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
    File f = fileFor(uri);
    if (f == null) throw new FileNotFoundException(String.valueOf(uri));
    int flags = ParcelFileDescriptor.MODE_READ_ONLY;
    if (mode != null && mode.contains("w")) {
      flags = ParcelFileDescriptor.MODE_READ_WRITE | ParcelFileDescriptor.MODE_CREATE | ParcelFileDescriptor.MODE_TRUNCATE;
    }
    return ParcelFileDescriptor.open(f, flags);
  }

  @Override public Cursor query(Uri uri, String[] proj, String sel, String[] args, String sort) {
    File f = fileFor(uri);
    if (f == null || !f.exists()) return null;
    String[] cols = proj != null ? proj : new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
    MatrixCursor c = new MatrixCursor(cols, 1);
    Object[] row = new Object[cols.length];
    for (int i = 0; i < cols.length; i++) {
      if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) row[i] = f.getName();
      else if (OpenableColumns.SIZE.equals(cols[i])) row[i] = f.length();
      else row[i] = null;
    }
    c.addRow(row);
    return c;
  }

  @Override public String getType(Uri uri) {
    String n = uri == null ? "" : String.valueOf(uri.getLastPathSegment()).toLowerCase();
    if (n.endsWith(".png")) return "image/png";
    if (n.endsWith(".pdf")) return "application/pdf";
    return "image/jpeg";
  }

  @Override public Uri insert(Uri uri, ContentValues v) { return null; }
  @Override public int delete(Uri uri, String s, String[] a) { return 0; }
  @Override public int update(Uri uri, ContentValues v, String s, String[] a) { return 0; }
}
