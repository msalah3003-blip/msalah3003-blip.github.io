#!/usr/bin/env bash
# point 22, measured on a device instead of described.
#
# What it proves, in order:
#   1. a web page opens inside the app, in the app's own site browser (SiteBrowserActivity), not in
#      another app's browser;
#   2. the app can be closed and killed;
#   3. the same site still sees its session cookie after the app is reopened - that is "the session is
#      kept between app opens", measured, not asserted.
#
# The page reports itself into logcat ("POINT22_SET ..." / "POINT22_AFTER ..."), so this run FAILS when
# the cookie is not really there. The screenshots are the second half of the evidence, not the only one.
set -e

PKG=com.empire.control.dev
ACT=$PKG/com.empire.control.SiteBrowserActivity
OUT=ci/point22/out
APK=$(find apk -name '*.apk' | head -1)
echo "apk=$APK"; test -f "$APK"

mkdir -p "$OUT"
adb install -r "$APK"
adb shell pm grant $PKG android.permission.POST_NOTIFICATIONS || true

# The browser screen is not exported (on purpose: no other app should be able to drive his browser), so
# the harness needs root to start it directly. This image allows it; a Play image would not.
adb root || true
sleep 5
adb wait-for-device
adb reverse tcp:8099 tcp:8099
adb shell logcat -c || true

echo "=== 1) a site opens INSIDE the app ==="
adb shell am start -W -n $ACT --es url 'http://localhost:8099/in.html' || true
sleep 9
adb shell screencap -p /sdcard/p22-1-inside.png
adb pull /sdcard/p22-1-inside.png "$OUT/point22-1-inside.png"

echo "=== 2) the app is closed the way a person closes it: home, then killed ==="
adb shell input keyevent KEYCODE_HOME || true
sleep 4
adb shell am force-stop $PKG
sleep 2

echo "=== 3) the same site after the app is reopened ==="
adb shell am start -W -n $ACT --es url 'http://localhost:8099/out.html' || true
sleep 9
adb shell screencap -p /sdcard/p22-2-after-restart.png
adb pull /sdcard/p22-2-after-restart.png "$OUT/point22-2-after-restart.png"

adb shell logcat -d > /tmp/p22-logcat.txt || true
echo "--- what the app's browser logged ---"
grep -a "EmpireSite" /tmp/p22-logcat.txt | tail -6 || true
echo "--- what the page logged ---"
grep -a "POINT22" /tmp/p22-logcat.txt || true

echo "=== assertions ==="
grep -aq "EmpireSite.*loaded host=localhost" /tmp/p22-logcat.txt || { echo "POINT22=FAIL the app's own browser never loaded the page"; exit 1; }
grep -aq "POINT22_SET cookie=empire_session=ok" /tmp/p22-logcat.txt || { echo "POINT22=FAIL the page could not set its cookie inside the app"; exit 1; }
grep -aq "POINT22_AFTER cookie=.*empire_session=ok" /tmp/p22-logcat.txt || { echo "POINT22=FAIL the session did not survive the app being closed and reopened"; exit 1; }
echo "POINT22=PASS"
