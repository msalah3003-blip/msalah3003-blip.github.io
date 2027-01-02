#!/usr/bin/env bash
# blogpublish.sh — publish ONE post to the Blogger blog and prove it published.
# Runs in the tools box (needs the \`tools\` CLI and a live cloud-browser lease).
# Fails loudly. Never retries a publish: Blogger has no delete, so a blind retry
# can leave a duplicate post on the blog.
set -uo pipefail

BLOG_ID="${BLOGPUB_BLOG_ID:-3042302932761023030}"
LOG="${BLOGPUB_LOG:-/tmp/blogpublish.log}"
LEASE=""; TITLE_FILE=""; HTML_FILE=""; CM_SCRIPT=""; TITLE_INLINE=""; EXPECT_DATE=""; DRY=0

while [ $# -gt 0 ]; do
 case "$1" in
 --lease) LEASE="$2"; shift 2;;
 --title-file) TITLE_FILE="$2"; shift 2;;
 --html-file) HTML_FILE="$2"; shift 2;;
 --cm-script) CM_SCRIPT="$2"; shift 2;; # workspace path to a JS file that sets the body
 --title) TITLE_INLINE="$2"; shift 2;; # or pass the title inline
 --expect-date) EXPECT_DATE="$2"; shift 2;; # e.g. "23 ديسمبر"; default = today in Cairo
 --dry-run) DRY=1; shift;;
 *) echo "unknown arg: $1" >&2; exit 64;;
 esac
done

log() { printf '{"ts":"%s","result":"%s","title":"%s","reason":"%s"}\n' \
 "$(TZ=Africa/Cairo date -Is)" "$1" "${TITLE_SHORT:-}" "$2" >> "$LOG"; }

die() { echo "BLOGPUB FAIL: $*" >&2; log fail "$*"; exit 2; }

[ -n "$LEASE" ] || die "no --lease"
if [ -n "$TITLE_INLINE" ]; then TITLE="$TITLE_INLINE"; else
 [ -f "$TITLE_FILE" ] || die "title file not found: $TITLE_FILE"; TITLE="$(cat "$TITLE_FILE")"; fi
{ [ -n "$CM_SCRIPT" ] || [ -f "$HTML_FILE" ]; } || die "need --cm-script or --html-file"
TITLE_SHORT="${TITLE:0:40}"
[ -n "$TITLE" ] || die "empty title"

# Cairo date, Arabic month name, e.g. "23 ديسمبر"
MONTHS=(يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر)
if [ -z "$EXPECT_DATE" ]; then
 D=$(TZ=Africa/Cairo date +%-d); M=$(TZ=Africa/Cairo date +%-m)
 EXPECT_DATE="$D ${MONTHS[$((M-1))]}"
fi

page_text() { tools cloud_browser read-page --lease-id="$LEASE" --tab-id="${TAB:-1}" --format=text 2>&1; }
page_ax() { tools cloud_browser read-page --lease-id="$LEASE" --tab-id="${TAB:-1}" 2>&1; }
# ax lines look like: textbox "العنوان" value="..." [ref=n123]
# so allow anything between the label and the ref marker
ref_of() { grep -oE "$1[^]]*\[ref=n[0-9]+\]" | grep -oE 'n[0-9]+' | head -1; }
published_count() { page_text | grep -oE 'المشاركات المنشورة \(([0-9]+)\)' | grep -oE '[0-9]+' | head -1; }

# 1. Posts list: duplicate guard + baseline count
tools cloud_browser navigate --lease-id="$LEASE" --tab-id="${TAB:-1}" \
 --url "https://www.blogger.com/blog/posts/$BLOG_ID" --wait-until=load >/dev/null 2>&1
sleep 5
LIST="$(page_text)"
echo "$LIST" | grep -q "المشاركات المنشورة" || die "posts list did not load (no published-count text)"
DRAFT_URL=""
if printf '%s' "$LIST" | grep -Fq "$TITLE"; then
 BLOCK="$(printf '%s\n' "$LIST" | grep -A6 -F "$TITLE" | head -8)"
 if printf '%s' "$BLOCK" | grep -q "تم نشرها"; then
 die "already published with this exact title - not creating a second one"
 fi
 if printf '%s' "$BLOCK" | grep -q "مسودة"; then
 DRAFT_URL="$(page_ax | awk -v t="$TITLE" 'index($0,t){f=1} f && /post\/edit\/[0-9]+\/[0-9]+/ {print; exit}' \
 | grep -oE 'https://www\.blogger\.com/blog/post/edit/[0-9]+/[0-9]+' | head -1)"
 [ -n "$DRAFT_URL" ] || die "a draft with this title exists but its edit link was not found - finish it by hand"
 echo "BLOGPUB: draft with this title exists - filling that draft, not creating a new post"
 else
 die "a post with this exact title already exists (state unclear) - not creating a second one"
 fi
fi
BEFORE="$(published_count)"
[ -n "$BEFORE" ] || die "could not read the published count before publishing"

if [ "$DRY" = "1" ]; then
 echo "BLOGPUB DRY: list ok, no duplicate, published=$BEFORE, expect date '$EXPECT_DATE'"
 log dry "list ok, published=$BEFORE"
 exit 0
fi

# 2. New post
if [ -n "$DRAFT_URL" ]; then
 tools cloud_browser navigate --lease-id="$LEASE" --tab-id="${TAB:-1}" --url "$DRAFT_URL" --wait-until=load >/dev/null 2>&1
 sleep 5
else
 REF="$(page_ax | ref_of 'button "إنشاء مشاركة جديدة"')"
 [ -n "$REF" ] || die "no 'new post' button on the posts list"
 tools cloud_browser click --lease-id="$LEASE" --ref="$REF" --json >/dev/null 2>&1
 sleep 6
fi

# the editor takes a few seconds to mount its CodeMirror; wait for it, do not guess
# ٢/١ ١١:٤٥ (main): المحرّر بقى بيتحمّل بعد ~٤٠ ثانية، والانتظار القديم (٨×٣=٢٤ث) كان بيسقط
# بوست سليم. بقى ٢٠ محاولة × ٣ ثواني = ٦٠ ثانية، وبيوقف أول ما الكود يونت.
READY=0
for i in $(seq 1 20); do
 if tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" \
 --script 'const w=document.querySelector(".CodeMirror"); return {cm:!!(w&&w.CodeMirror)};' --json 2>&1 \
 | grep -q '"cm":true'; then READY=1; break; fi
 sleep 3
done
[ "$READY" = "1" ] || die "editor never mounted a CodeMirror body (waited ~60s)"

# 3. Title by real keystrokes (Blogger ignores synthetic value sets)
TREF=""
for i in 1 2 3 4 5 6 7 8; do
 AX="$(page_ax)"
 TREF="$(printf '%s' "$AX" | ref_of 'textbox "العنوان"')"
 [ -n "$TREF" ] && break
 sleep 3
done
[ -n "$TREF" ] || die "editor did not open (no title textbox after ~24s)"
if [ -z "$DRAFT_URL" ]; then
tools cloud_browser click --lease-id="$LEASE" --ref="$TREF" --json >/dev/null 2>&1
sleep 1
# Always type the title inline: --value-file resolves in the workspace box, not here,
# and a missing file there silently typed nothing (a post once published with no title).
tools cloud_browser form-input --lease-id="$LEASE" --tab-id="${TAB:-1}" --mode=keystrokes \
 --value "$TITLE" --json >/dev/null 2>&1
sleep 2
TLEN="$(tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" \
 --script 'const t=document.querySelector("input[aria-label*=العنوان]"); return {len:t?t.value.trim().length:0};' --json 2>&1 \
 | grep -oE 'len[^0-9]*[0-9]+' | grep -oE '[0-9]+' | tail -1)"
[ "${TLEN:-0}" -gt 20 ] || die "title field is empty or whitespace only after typing (len=${TLEN:-0}) - NOT publishing a titleless post"
printf '%s' "$TITLE" | tr -d '[:space:]' | grep -q . || die "title is empty or whitespace only - NOT publishing"
fi

# 4. Body: the compose editor is CodeMirror in HTML mode
if [ -n "$CM_SCRIPT" ]; then CM_JS="$CM_SCRIPT"; else
CM_JS="$(mktemp)"
python3 - "$HTML_FILE" > "$CM_JS" <<'PY'
import json, sys
doc = open(sys.argv[1], encoding='utf-8').read()
print("""
(function(){
 var w=document.querySelector('.CodeMirror');
 if(!w||!w.CodeMirror) return {ok:false, err:'no CodeMirror'};
 w.CodeMirror.setValue(%s);
 return {ok:true, len:w.CodeMirror.getValue().length};
})()
""" % json.dumps(doc, ensure_ascii=False))
PY
fi
# Blogger sometimes re-renders the editor just after it mounts and wipes what was
# set. Set, read back, and try again before giving up. Never publish on a guess.
BODY_LEN=0
for attempt in 1 2 3; do
 tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" --script-file "$CM_JS" --json 2>&1 \
 | grep -q '"ok":true' || die "could not set the body (CodeMirror missing?)"
 sleep 2
 BODY_LEN="$(tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" \
 --script 'const w=document.querySelector(".CodeMirror"); return w&&w.CodeMirror?w.CodeMirror.getValue().length:0;' --json 2>&1 \
 | grep -oE '[0-9]+' | tail -1)"
 if [ "${BODY_LEN:-0}" -gt 500 ]; then break; fi
 echo "BLOGPUB: body read back as ${BODY_LEN:-0} (attempt $attempt) - setting it again"
 sleep 3
done
[ -n "$CM_SCRIPT" ] || rm -f "$CM_JS"
[ "${BODY_LEN:-0}" -gt 500 ] || die "body is empty or too short after 3 attempts (len=${BODY_LEN:-0})"

# 4b. GATE (blocks): the FINAL body's rendered text must clear 300 chars.
# Measured on what is actually in the editor, with scripts, styles and tags stripped.
TEXT_JS='const w=document.querySelector(".CodeMirror"); if(!w||!w.CodeMirror) return {len:-1};
var d=document.createElement("div"); d.innerHTML=w.CodeMirror.getValue();
Array.prototype.forEach.call(d.querySelectorAll("script,style,noscript"),function(e){e.remove();});
var t=(d.textContent||"").replace(/\s+/g," ").trim();
return {len:t.length};'
TEXTLEN="$(tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" --script "$TEXT_JS" --json 2>&1 \
 | grep -oE 'len[^0-9-]*[0-9]+' | grep -oE '[0-9]+' | head -1)"
[ "${TEXTLEN:-0}" -ge 300 ] || die "body text is ${TEXTLEN:-0} chars after stripping markup - the 300-char gate blocks this post, NOT publishing"
echo "BLOGPUB: body text ${TEXTLEN} chars (gate 300)"

# 4c. WARN ONLY (never blocks): images in the final body that fail to load.
IMG_JS='const w=document.querySelector(".CodeMirror"); if(!w||!w.CodeMirror) return {broken:[]};
var d=document.createElement("div"); d.innerHTML=w.CodeMirror.getValue();
var srcs=Array.prototype.map.call(d.querySelectorAll("img"),function(i){return i.getAttribute("src")||"";}).filter(Boolean);
function check(u){return new Promise(function(res){var im=new Image(); var done=false;
 function fin(ok){if(!done){done=true;res(ok?null:u);}}
 im.onload=function(){fin(true);}; im.onerror=function(){fin(false);};
 setTimeout(function(){fin(false);},6000); im.src=u;});}
var out=[]; for(var i=0;i<srcs.length;i++){var bad=await check(srcs[i]); if(bad) out.push(bad);} 
return {broken:out};'
BROKEN="$(tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" --script "$IMG_JS" --json 2>&1 | grep -oE 'broken[^]]*]' | head -1)"
case "$BROKEN" in
 *'[]'*) echo "BLOGPUB: images ok" ;;
 "") echo "BLOGPUB WARN: could not check images (no result)" ;;
 *) echo "BLOGPUB WARN: broken images in body: $BROKEN" ;;
esac

# 5. Publish, then the confirm dialog (without it the post stays a draft)
AX="$(page_ax)"
PREF="$(printf '%s' "$AX" | ref_of 'button "نشر"')"
[ -n "$PREF" ] || die "no publish button"
tools cloud_browser click --lease-id="$LEASE" --ref="$PREF" --json >/dev/null 2>&1

# The confirm dialog can take 8-12 seconds to render, and its buttons are not in
# the accessibility tree (only a JS query sees them). Poll for it - 20 seconds is
# a ceiling, not a sleep - and click it the moment it is there. If it never shows
# up the post stays a draft: fail loudly, never retry the publish, never create a
# second post.
CONFIRM_JS='const sp=Array.from(document.querySelectorAll("span")).filter(function(e){return e.innerText.trim()==="تأكيد" && e.getBoundingClientRect().width>0;});
if(!sp.length) return {ok:false};
var b=sp[0].closest("[role=button],button,div[jsaction]")||sp[0];
b.click();
return {ok:true};'
CONFIRMED=0
for i in 1 2 3 4 5 6 7 8 9 10; do
 if tools cloud_browser execute-js --lease-id="$LEASE" --tab-id="${TAB:-1}" \
  --script "$CONFIRM_JS" --json 2>&1 | grep -q '"ok":true'; then
  CONFIRMED=1; break
 fi
 sleep 2
done
[ "$CONFIRMED" = "1" ] || die "confirm dialog never appeared within 20s after publish - NOT retrying; the post is still a draft, finish it by hand"
sleep 7

# 6. Prove it: posts list must show one more published post, this title, not مسودة, right date
tools cloud_browser navigate --lease-id="$LEASE" --tab-id="${TAB:-1}" \
 --url "https://www.blogger.com/blog/posts/$BLOG_ID" --wait-until=load >/dev/null 2>&1
sleep 5
LIST="$(page_text)"
AFTER="$(published_count)"
[ -n "$AFTER" ] || die "could not read the published count after publishing"
[ "$AFTER" -gt "$BEFORE" ] || die "published count did not increase ($BEFORE -> $AFTER): post is still a draft"

BLOCK="$(printf '%s\n' "$LIST" | grep -A6 -F "${TITLE:0:30}" | head -8)"
printf '%s' "$BLOCK" | grep -q "تم نشرها" || die "post row does not read 'تم نشرها' - treat as draft"
printf '%s' "$BLOCK" | grep -q "$EXPECT_DATE" || die "post date is not '$EXPECT_DATE' (blog timezone drift?)"

echo "BLOGPUB OK: published=$BEFORE->$AFTER date='$EXPECT_DATE' title='$TITLE_SHORT'"
log ok "published=$BEFORE->$AFTER date='$EXPECT_DATE'"
