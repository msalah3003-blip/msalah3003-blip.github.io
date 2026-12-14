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

/** v2.2.29: hands the downloaded update APK to the system installer over content:// (file:// is blocked since API 24). */
public class ApkProvider extends ContentProvider {
  /* 2.11.0: the authority is the package name, not a literal. A second build of the app (the .dev test
     build) declares ${applicationId}.apk, and two installed apps may not share a provider authority. */
  private static String AUTH = "com.empire.control.apk";

  static Uri uriFor(File f) { return Uri.parse("content://" + AUTH + "/" + f.getName()); }

  private File fileFor(Uri u) {
    String n = u == null ? null : u.getLastPathSegment();
    if (n == null || n.contains("/") || n.contains("..")) return null;
    return new File(getContext().getCacheDir(), "apk/" + n);
  }

  @Override public boolean onCreate() {
    try { AUTH = getContext().getPackageName() + ".apk"; } catch (Throwable t) {}
    return true;
  }

  @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
    File f = fileFor(uri);
    if (f == null || !f.exists()) throw new FileNotFoundException(String.valueOf(uri));
    return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY);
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

  @Override public String getType(Uri uri) { return "application/vnd.android.package-archive"; }
  @Override public Uri insert(Uri uri, ContentValues v) { return null; }
  @Override public int delete(Uri uri, String s, String[] a) { return 0; }
  @Override public int update(Uri uri, ContentValues v, String s, String[] a) { return 0; }
}
