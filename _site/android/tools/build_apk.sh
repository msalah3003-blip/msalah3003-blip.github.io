#!/bin/sh
# build_apk.sh - the one recipe for a signed Empire Control APK.
#
# The app is built from a BUILD TREE: a copy of android/ that carries local.properties (sdk.dir)
# and has the signing keystore wired in through the environment. This repository is the mirror the
# screens are edited in, not the directory gradle runs against. That split is real, so this script
# measures it and prints it on every build instead of letting the next person discover it.
#
#   tools/build_apk.sh --tree /tmp/ow-reverse --version 2.10.11 --code 408
#
# Requires in the environment: JAVA_HOME, KS_FILE, KS_PASS, and a gradle binary on PATH or in
# $GRADLE_BIN. Refuses with a plain sentence when it is pointed at the repository.
set -e

TREE=""; VER=""; CODE=""; GRADLE_BIN="${GRADLE_BIN:-gradle}"
while [ $# -gt 0 ]; do
  case "$1" in
    --tree) TREE="$2"; shift 2 ;;
    --version) VER="$2"; shift 2 ;;
    --code) CODE="$2"; shift 2 ;;
    --gradle) GRADLE_BIN="$2"; shift 2 ;;
    *) echo "build_apk: unknown argument $1"; exit 2 ;;
  esac
done

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/.." && pwd)

[ -n "$TREE" ] || { echo "build_apk: --tree is required (the build tree, not the repo)"; exit 2; }
[ -n "$VER" ] || { echo "build_apk: --version is required"; exit 2; }
[ -n "$CODE" ] || { echo "build_apk: --code is required"; exit 2; }

TREE=$(cd "$TREE" 2>/dev/null && pwd) || { echo "build_apk: $TREE does not exist"; exit 2; }

# --- preflight: the repository is not a build tree. Say that, in words.
if [ "$TREE" = "$REPO" ]; then
  echo "build_apk: ابنِ من الشجرة، الريبو ناقص."
  echo "build_apk: this is the repository ($REPO). It has no local.properties (sdk.dir) and no"
  echo "build_apk: signing keystore, and it is not the directory the last APK came from."
  echo "build_apk: copy android/ to a build tree, add local.properties, then point --tree at it."
  exit 3
fi
[ -f "$TREE/app/build.gradle" ] || { echo "build_apk: $TREE has no app/build.gradle - not a build tree"; exit 3; }
[ -f "$TREE/local.properties" ] || { echo "build_apk: $TREE has no local.properties (sdk.dir) - not a build tree"; exit 3; }
for v in JAVA_HOME KS_FILE KS_PASS; do
  eval "val=\$$v"
  [ -n "$val" ] || { echo "build_apk: $v is not set; a release build needs the JDK, the keystore and its password"; exit 3; }
done

# --- the measured gap: repo screens vs the tree's screens, printed on every build
echo "build_apk: repo vs tree"
python3 "$HERE/tree_diff.py" --tree "$TREE" || true

# --- the repo's screens are what ships: copy them in, then re-measure
cp "$REPO/app/src/main/assets/index.html" "$TREE/app/src/main/assets/index.html"
echo "build_apk: screens synced from the repo"
python3 "$HERE/tree_diff.py" --tree "$TREE"

# --- version: written from the two numbers given here, never a literal someone forgot to bump
python3 - "$TREE/app/build.gradle" "$VER" "$CODE" <<'PY'
import io, re, sys
p, ver, code = sys.argv[1], sys.argv[2], sys.argv[3]
s = io.open(p, encoding='utf-8').read()
if not re.search(r"versionCode\s+\d+", s) or not re.search(r'versionName\s+"[^"]*"', s):
    raise SystemExit('version markers not found in build.gradle')
s2 = re.sub(r"versionCode\s+\d+", "versionCode %s" % code, s)
s2 = re.sub(r'versionName\s+"[^"]*"', 'versionName "%s"' % ver, s2)
io.open(p, 'w', encoding='utf-8').write(s2)
print('build_apk: version %s / %s' % (ver, code))
PY
python3 - "$TREE/app/src/main/assets/index.html" "$VER" "$CODE" <<'PY'
import io, re, sys
p, ver, code = sys.argv[1], sys.argv[2], sys.argv[3]
s = io.open(p, encoding='utf-8').read()
s2, n = re.subn(r"const BUILD_STAMP='[^']*';", "const BUILD_STAMP='%s/%s';" % (ver, code), s)
assert n == 1, 'BUILD_STAMP marker missing from index.html'
io.open(p, 'w', encoding='utf-8').write(s2)
print('build_apk: build stamp %s/%s' % (ver, code))
PY

# --- account names for the money screen.
# The published feed carries no account identity (order of 12 Dec, commit c9b2d244: the feed is on
# GitHub Pages and anyone with the link can read it). The screen still has to name its rows, so the
# names are baked into the build from a local file that is never committed and never served.
# No file means no names: the screen says «بدون اسم» rather than inventing a number as an identity.
# Order of preference:
#   1. $MON_NAMES_FILE, if the caller points at a file
#   2. the Worker's KV key `mon:names`, read with the Cloudflare token from the vault
#   3. no names at all: rows say «بدون اسم» instead of a number pretending to be an identity
NAMES_FILE="${MON_NAMES_FILE:-/tmp/mon-names.json}"
CF_TOKEN_FILE="${CF_TOKEN_FILE:-/home/sandbox/.vault/cloudflare-api-token-oneworld-wrangler-e36c46/password}"
if [ ! -f "$NAMES_FILE" ] && [ -f "$CF_TOKEN_FILE" ]; then
python3 - "$NAMES_FILE" "$CF_TOKEN_FILE" <<'PY'
import json, sys, urllib.request
out, tokfile = sys.argv[1], sys.argv[2]
tok = open(tokfile).read().strip()
url = ('https://api.cloudflare.com/client/v4/accounts/946d55ea3a94dc25b0a56326679e850b'
       '/storage/kv/namespaces/7fa6f8cab7be4252a0845a41f974c956/values/mon:names')
r = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok,
                                         'User-Agent': 'one-world-build'})
try:
    with urllib.request.urlopen(r, timeout=60) as resp:
        names = json.loads(resp.read().decode('utf-8'))
    open(out, 'w', encoding='utf-8').write(json.dumps(names, ensure_ascii=False, sort_keys=True))
    print('build_apk: %d account names read from KV mon:names' % len(names))
except Exception as e:
    print('build_apk: could not read mon:names from KV (%s) — rows stay unnamed' % e)
PY
fi
if [ -f "$NAMES_FILE" ]; then
python3 - "$TREE/app/src/main/assets/index.html" "$NAMES_FILE" <<'PY'
import io, json, re, sys
p, nf = sys.argv[1], sys.argv[2]
names = json.load(open(nf, encoding='utf-8'))
s = io.open(p, encoding='utf-8').read()
lit = json.dumps(names, ensure_ascii=False, sort_keys=True)
s2, n = re.subn(r"var MON_NAMES=\{.*?\};", "var MON_NAMES=%s;" % lit, s, count=1, flags=re.S)
if n != 1:
    raise SystemExit('MON_NAMES marker missing from index.html')
io.open(p, 'w', encoding='utf-8').write(s2)
print('build_apk: %d account names baked in' % len(names))
PY
else
  echo "build_apk: no names file at $NAMES_FILE — money rows stay unnamed"
fi

# --- gates that catch the failures that ship a blank or leaking app
python3 - "$TREE/app/src/main/assets/index.html" <<'PY'
import io, re, sys
p = sys.argv[1]
s = io.open(p, encoding='utf-8').read()
bad = [m for m in ['"has_password_in_vault":false', 'اختبار موضع الشريط', 'app.local', '127.0.0.1',
                   'window.__r(', 'harness_no_hub'] if m in s]
sup = [k for k in ['160.662865', '160.66', '12341', '12,341'] if k in s]
print('build_apk: leak markers %s' % (bad or 'none'))
print('build_apk: superseded values %s' % (sup or 'none'))
blocks = re.findall(r'<script[^>]*>(.*?)</script>', s, re.S)
io.open('/tmp/_build_gate.js', 'w', encoding='utf-8').write('\n;\n'.join(blocks))
print('build_apk: script blocks %d' % len(blocks))
sys.exit(1 if bad or sup else 0)
PY
node --check /tmp/_build_gate.js || { echo "build_apk: index.html script has a syntax error"; exit 1; }
echo "build_apk: js syntax OK"

# --- build and sign
"$GRADLE_BIN" -p "$TREE" :app:assembleRelease --offline --console=plain

OUT="$TREE/app/build/outputs/apk/release/app-release.apk"
[ -f "$OUT" ] || { echo "build_apk: gradle produced no APK"; exit 1; }
DEST="/downloads/One-World-$VER-$CODE.apk"
cp "$OUT" "$DEST"
echo "build_apk: $DEST"
echo "build_apk: next - run the load gate and render the changed screen before handing this to anyone"
