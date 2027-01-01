package com.empire.control;

/** 2.7.4: one update notification per version, never twice.
 *  Kept as a pure function so the rule can be run and shown, not just read. */
public class UpdRule {
  static boolean shouldNotify(int installedVc, int remoteVc, int lastNotifiedVc) {
    if (remoteVc <= 0) return false;            // no version in the manifest: nothing to announce
    if (remoteVc <= installedVc) return false;  // this build already has it
    return remoteVc > lastNotifiedVc;           // not already announced
  }
}
