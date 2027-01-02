#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""push_tree.py — commit many files to the repo as ONE commit, through the git trees API.

The contents API commits one file at a time; the loop needs a single commit per cycle.
Token is read from the file named by ALA_TOKEN_FILE, never printed, and shredded by the caller.

    ALA_TOKEN_FILE=... python3 tools/push_tree.py --message "..." --map local=repo [--map ...]
"""
import argparse
import base64
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TAKABLE = re.compile(r"^ala-ras-kol-daqiqa/(?!trends/|all-pages\.html)(?:[^/]+/)*index\.html$")


def _state_path():
    """ملف بصمات الدفع. ٢/١ ١١:٣٤ (main): push-state.json بقى عليه وكيلين — كل وكيل ليه ملفه.
    ALA_PUSH_STATE بيحدد المسار (نسبي لجذر ala-ras-build)، والافتراضي القديم لو مش متحدد."""
    p = os.environ.get("ALA_PUSH_STATE")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if p:
        return p if os.path.isabs(p) else os.path.join(root, p)
    return os.path.join(root, "data", "push-state.json")


def log_take(paths, prev_shas):
    """سطر في known-issues.txt لكل --take: الملفات + النسخة اللي كانت + الوقت (main، ٢/١ ٠٩:٣٨)."""
    import datetime as _dt
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "known-issues.txt")
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        with open(f, "a", encoding="utf-8") as fh:
            fh.write("\n[--take · %s] كتبت فوق نسخة وكيل تاني على %d ملف مولّد:\n" % (stamp, len(paths)))
            for p_ in paths:
                fh.write("  · %s (النسخة اللي كانت: %s)\n" % (p_, (prev_shas.get(p_) or "?")[:12]))
    except Exception as e:  # noqa: BLE001
        print("take_log_failed:", e)


AUTHOR = {"name": "عالم واحد", "email": "349231611+msalah3003-blip@users.noreply.github.com"}

# ٣١/١٢ (main ٠٩:١٩): «أي أداة بتدفع بتوكن محمد لازم تعلن نفسها في الكوميت.»
# الكوميت بيطلع باسم محمد لأن ده حساب الدفع، وده مش معناه إنه اللي كتبه. من غير سطر
# `Agent:` الرقم اللي بيتكتب في `git log` بيبقى باسمه ومصدره مش معروف. الأداة بقت
# ترفض تدفع من غير هوية معلنة: `AGENT_ID=agent-01…` في البيئة، أو `--agent agent-01…`.
AGENT_ID_RE = __import__("re").compile(r"^agent-01[A-Z0-9]{24}$")


def agent_trailer(explicit=None):
    """سطر `Agent:` اللي بيتحط في نهاية رسالة الكوميت. مفيش هوية = مفيش دفع."""
    who = (explicit or os.environ.get("AGENT_ID") or "").strip()
    if not AGENT_ID_RE.match(who):
        raise SystemExit(
            "push_tree: مفيش هوية وكيل. حدّد AGENT_ID=agent-01… أو --agent agent-01… — "
            "الأداة مش بتدفع كوميت باسم محمد من غير سطر Agent: يقول مين عمله.")
    return "Agent: " + who


def with_agent_trailer(message, trailer):
    """رسالة الكوميت + سطر الهوية مرة واحدة، حتى لو الرسالة فيها سطر قديم."""
    body = (message or "").rstrip()
    lines = [ln for ln in body.split("\n") if not ln.strip().startswith("Agent:")]
    return "\n".join(lines).rstrip() + "\n\n" + trailer
OWNER = "msalah3003-blip"
REPO = "msalah3003-blip.github.io"
BRANCH = "main"
API = "https://api.github.com/repos/%s/%s" % (OWNER, REPO)


def call(method, path, token, body=None, absolute=False):
    url = path if absolute else API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "ala-ras-push/1.0",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read().decode("utf-8", "replace").strip()
            # 204 No Content (the dispatch endpoint) has no body to parse
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8", "replace") or "{}")


# ---------------------------------------------------------------------------------------------
# البوّابة: الشجرة المخدومة بتستقبل بس اللي القارئ بيحتاجه.
# كانت blocklist، والـblocklist بتفشل لما حد يضيف ملف جديد. دي allowlist: أي حاجة مش معروفة
# إنها بتتخدم على المتصفح بتترفض، حتى لو حد نسي يحدّث القايمة.
# ---------------------------------------------------------------------------------------------
SERVED = "ala-ras-kol-daqiqa/"
SERVE_EXT = {".html", ".css", ".js", ".xml", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".svg",
             ".ico", ".gif", ".avif", ".woff", ".woff2", ".ttf", ".mp3", ".m4a", ".mp4"}
# استثناءات مشروحة: ملفات بيانات بيقراها البناء من جوه الشجرة المخدومة (مش بيطلبها المتصفح،
# بس نقلها بيكسر البناء، فبتفضل هنا ومفيش غيرها).
SERVE_EXCEPTIONS = {"ala-ras-kol-daqiqa/img/credits.json", "ala-ras-kol-daqiqa/share/index.json"}
# 26 Dec (main): `ala-ras-kol-daqiqa/COORDINATION.md` كان هنا كاستثناء. السجل انتقل للريبو
# الخاص، فالمسار مش موجود خلاص والاستثناء ملوش لازمة.


def served_ok(path):
    """True لو المسار ده مسموح يتحط في المجلد المخدوم."""
    if not path.startswith(SERVED):
        return True                     # شجرة المصدر برّه المجلد المخدوم مسموحة
    if path in SERVE_EXCEPTIONS:
        return True
    return os.path.splitext(path)[1].lower() in SERVE_EXT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--message")
    ap.add_argument("--agent", default=None, help="agent-01… (or set AGENT_ID); required")
    ap.add_argument("--take", action="store_true",
                    help="اكتب فوق ملف اتغيّر من وكيل تاني (الافتراضي: بنسيبه)")
    ap.add_argument("--map", action="append", default=[], help="localpath=repopath")
    ap.add_argument("--map-file", default=None, help="one localpath=repopath per line")
    ap.add_argument("--delete", action="append", default=[], help="repo path to delete")
    ap.add_argument("--drift", action="store_true", help="list files the other agent changed")
    args = ap.parse_args()
    if args.drift:
        return drift()
    pairs = list(args.map)
    if args.map_file:
        pairs += [ln.strip() for ln in open(args.map_file, encoding="utf-8") if ln.strip()]
    commit_message = with_agent_trailer(args.message, agent_trailer(args.agent))
    token = open(os.environ["ALA_TOKEN_FILE"], encoding="utf-8").read().strip()

    st, ref = call("GET", "/git/ref/heads/" + BRANCH, token)
    if st != 200:
        print("ref read failed", st, ref.get("message"))
        return 1
    base_commit = ref["object"]["sha"]
    st, commit = call("GET", "/git/commits/" + base_commit, token)
    base_tree = commit["tree"]["sha"]

    # الشجرة البعيدة مرة واحدة: كل ملف ليه بصمة git معروفة، فالملفات اللي مش اتغيرت
    # مش محتاجة تترفع تاني. الدفعة الكاملة (300 ملف وصور) كانت بتعدّي دقيقتين وتفشل.
    st, rt = call("GET", "/git/trees/%s?recursive=1" % base_tree, token)
    remote_sha = {}
    if st == 200:
        for e in rt.get("tree") or []:
            if e.get("type") == "blob":
                remote_sha[e["path"]] = e["sha"]

    def git_blob_sha(data):
        h = hashlib.sha1()
        h.update(b"blob %d\0" % len(data))
        h.update(data)
        return h.hexdigest()

    # ٢/١: ملف اتغيّر على الفرع ومش إحنا اللي غيّرناه = شغل وكيل تاني. بنسيبه.
    # قبل كده `--drift` كان بيبلّغ بس، والدفع كان بيكتب فوقه — ١١٠ ملف ترند اتلمسوا
    # من أكتر من وكيل في أسبوع واحد.
    mine = {}
    _mine_path = _state_path()
    if os.path.exists(_mine_path):
        try:
            mine = (json.load(open(_mine_path, encoding="utf-8")) or {}).get("files") or {}
        except Exception:  # noqa: BLE001
            mine = {}
    entries, todo, left, took = [], [], [], []
    for pair in pairs:
        local, remote = pair.split("=", 1)
        blob = open(local, "rb").read()
        sha = git_blob_sha(blob)
        if remote_sha.get(remote) == sha:
            continue                      # نفس المحتوى على الشجرة: مفيش رفع
        was_mine = mine.get(remote)
        if was_mine and remote_sha.get(remote) and remote_sha.get(remote) != was_mine:
            if not args.take:
                left.append(remote)
                continue
            if not TAKABLE.match(remote):
                print("take_refused: %s — مسار مش مولّد، --take مش مسموح عليه" % remote)
                return 1
            took.append(remote)
        todo.append((remote, blob, sha))
    if left:
        print("their_edit=%d — ملفات اتغيّرت من وكيل تاني، ومش بدفع فوقها:" % len(left))
        for _p in left[:20]:
            print("   ", _p)
        if len(left) > 20:
            print("    ... و%d كمان" % (len(left) - 20))
        print("   (لو الملف بتاعك فعلًا وعايز تكتب فوقه: زوّد --take)")

    def upload(item):
        remote, blob, sha = item
        st, b = call("POST", "/git/blobs", token,
                     {"content": base64.b64encode(blob).decode(), "encoding": "base64"})
        return (remote, st, b)

    if todo:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for remote, st, b in pool.map(upload, todo):
                if st != 201:
                    print("blob failed", remote, st, b.get("message"))
                    return 1
                entries.append({"path": remote, "mode": "100644", "type": "blob", "sha": b["sha"]})
    if took:
        log_take(took, {p_: remote_sha.get(p_) for p_ in took})
        print("take_logged=%d (سطر في data/known-issues.txt)" % len(took))
    print("unchanged=%d uploaded=%d" % (len(pairs) - len(todo), len(todo)))
    refused = [e["path"] for e in entries if not served_ok(e["path"])]
    if refused:
        print("REFUSED: %d ملف مش من حق القارئ اتحاول يتدفع للمجلد المخدوم:" % len(refused))
        for r in refused[:20]:
            print("   ", r)
        print("   (الملفات دي مكانها شجرة المصدر، مش الشجرة المخدومة)")
        return 1
    if not entries and not args.delete:
        print("files=0 commit=none ref=ok (مفيش تغيير يستاهل كوميت)")
        return 0
    for path in args.delete:
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})

    # النشر تعاوني: وكيل تاني بيكتب على نفس الفرع. مفيش force، ولو الفرع اتحرك بين قراءتنا
    # وبين الدفع، بنقرا الـref من جديد ونبني الشجرة فوق اللي وصل (بدون ما نكتب فوق حد).
    st = upd = None
    for attempt in range(4):
        st, tree = call("POST", "/git/trees", token, {"base_tree": base_tree, "tree": entries})
        if st != 201:
            print("tree failed", st, tree.get("message"))
            return 1
        # الهوية: الاسم زي ما هو، والبريد noreply بتاع GitHub — عنوانه الشخصي ما يبقاش مؤلف
        # كوميتات في مستودع عام.
        st, new = call("POST", "/git/commits", token,
                       {"message": commit_message, "tree": tree["sha"], "parents": [base_commit],
                        "author": AUTHOR, "committer": AUTHOR})
        if st != 201:
            print("commit failed", st, new.get("message"))
            return 1
        st, upd = call("PATCH", "/git/refs/heads/" + BRANCH, token, {"sha": new["sha"]})
        if st in (200, 201):
            break
        print("ref moved under us (attempt %d): re-reading and rebuilding on top" % (attempt + 1))
        st2, ref = call("GET", "/git/ref/heads/" + BRANCH, token)
        if st2 != 200:
            print("ref read failed", st2, ref.get("message"))
            return 1
        base_commit = ref["object"]["sha"]
        st2, commit = call("GET", "/git/commits/" + base_commit, token)
        if st2 != 200:
            print("commit read failed", st2, commit.get("message"))
            return 1
        base_tree = commit["tree"]["sha"]
        time.sleep(2)
    print("files=%d commit=%s ref=%s" % (len(entries), new["sha"][:10],
                                         "ok" if st in (200, 201) else "FAILED %s" % st))
    # سجل البصمات: كل ملف كتبناه وبصمة الـblob اللي حطيناها. الدورة الجاية بتقارن بيه عشان
    # تعرف الملفات اللي وكيله غيّرها، وتسيبها في حالها.
    if st in (200, 201):
        state_path = _state_path()
        state = {}
        if os.path.exists(state_path):
            try:
                state = json.load(open(state_path, encoding="utf-8"))
            except Exception:  # noqa: BLE001
                state = {}
        files = state.setdefault("files", {})
        for e in entries:
            if e["sha"]:
                files[e["path"]] = e["sha"]
        # الملفات اللي كانت مطابقة على الفرع: بنسجّل بصمتها البعيدة برضه، عشان الـdrift ما يعدّهاش
        # «شغل حد تاني» وهي أصلًا بتاعتنا وما اتغيرتش.
        # ٢/١ ١١:٣٧: كان بيسجّل بصمة الملفات المطابقة على الفرع كأنها «بتاعتنا». ملف عمرنا ما
        # كتبناهوش بيتسجل باسمنا، وأول كوميت حد تاني عليه بيرجّع their_edit على ملف إحنا مالكناهوش
        # (ده اللي وقف push_and_verify.sh النهاردة وهو ملفي أنا). القاعدة: بصمة الملف المطابق
        # بتتسجل بس لو إحنا مالكينه قبل كده.
        for pair in pairs:
            remote = pair.split("=", 1)[1]
            if remote not in files and remote in remote_sha and remote in mine:
                files[remote] = remote_sha[remote]
        state["last_commit"] = new["sha"]
        state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        os.makedirs(os.path.dirname(state_path), exist_ok=True)
        json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # الـworkflow بيتبني على قايمة مسارات محددة (on.push.paths في
    # .github/workflows/ala-ras-kol-daqiqa.yml): data/trends/latest.json · editorial/** ·
    # gen.py · tools/** · src/** · بعض دفاتر data/ · الـworkflow نفسه.
    #
    # 2026-12-31 07:14 (main): كان بيتبعت dispatch لأي مسار بره editorial/ — يعني كل دفعة
    # فيها tools/ أو data/ أو img/ كانت بتعمل **تشغيلين**: واحد من push وواحد من dispatch،
    # في نفس الـconcurrency group، وجيت هاب بيلغي الزيادة قبل ما تبدأ.
    # القياس قبل الإصلاح (40 تشغيل من API الـworkflow): 20 push + 20 workflow_dispatch ·
    # 18 ملغي · 20 نجح · 2 شغال. يعني نص التشغيلات كانت بتتلغي.
    # القاعدة الجديدة: dispatch بس لما الكوميت ملمسش أي مسار الـpush trigger بيغطيه.
    # لو فيه مسار واحد مغطّى، الـpush بيكفي — والـdispatch الزيادة بتتلغي.
    _PUSH_TRIGGERED = (
        "data/trends/latest.json",
        "ala-ras-build/editorial/",
        "ala-ras-build/gen.py",
        "ala-ras-build/tools/",
        "ala-ras-build/src/",
        "ala-ras-build/data/quote-audit.json",
        "ala-ras-build/data/seen.json",
        "ala-ras-build/data/published.json",
        "ala-ras-build/data/novelty.json",
        "ala-ras-build/data/rss-pool.json",
        "ala-ras-build/data/rejected.json",
        ".github/workflows/ala-ras-kol-daqiqa.yml",
        # 2026-12-31 08:19 (main): الـworkflow بقى فيه `- 'ala-ras-kol-daqiqa/**'` (كوميت
        # 3a9b08789)، فكوميت الخريطة أو أي كوميت صفحات بقى بيشغّل push بنفسه. من غير السطر
        # ده كوميت الخريطة كان بيعمل push run + dispatch = تشغيلين وواحد يتلغي.
        "ala-ras-kol-daqiqa/",
    )
    # 2026-12-31 09:05: سجلات مش محتاجة بناء خالص: كوميت فيه سطر سجل دورة كان بياخد
    # dispatch وبيتبني الموقع كله عشان سطر لوج. لو كل المسارات في الكوميت من النوع ده،
    # مفيش dispatch — البناء مالوش لازمة على تغيير مش بيأثر على صفحة.
    _NO_BUILD = ("ala-ras-build/data/cycle-log.jsonl", "ala-ras-build/data/cycle-log.ala-ras.jsonl")
    paths = [e["path"] for e in entries]
    covered = any(any(q == p_ or (q.endswith("/") and p_.startswith(q)) for q in _PUSH_TRIGGERED)
                  for p_ in paths)
    log_only = bool(paths) and all(p_ in _NO_BUILD for p_ in paths)
    outside = [] if (covered or log_only) else paths
    # 2026-12-31 09:10 (main): مفيش dispatch وإنت مش متأكد إن مفيش تشغيل شغال.
    # run 1796 (fd46efdc2) اتبعت 07:05:32 و1795 كان لسه شغال، فاتلغي في نفس الـconcurrency
    # group. الهدف «٠ cancelled» مش «٠ dispatch». بنسأل الـAPI الأول، ولو فيه تشغيل
    # queued/in_progress بنسيب الـdispatch — الـpush اللي بعده أو الحارس في الدورة الجاية
    # هيغطي الكوميت ده.
    _RUNNING = ("queued", "in_progress", "requested", "waiting", "pending")
    if outside and st in (200, 201):
        _busy = None
        try:
            _rc, _d = call("GET", "/actions/workflows/ala-ras-kol-daqiqa.yml/runs?per_page=10", token)
            for _r in ((_d or {}).get("workflow_runs") or []):
                if _r.get("status") in _RUNNING:
                    _busy = _r
                    break
        except Exception as _e:  # noqa: BLE001
            print("dispatch: متخطّي — مقدرتش أقرا حالة التشغيلات (%s)" % type(_e).__name__)
            return 0 if st in (200, 201) else 1
        if _busy:
            print("dispatch: متخطّي — فيه تشغيل شغال (%s · %s · %s)، والـdispatch التاني بيتلغي"
                  % (_busy.get("status"), _busy.get("event"), _busy.get("created_at")))
            return 0 if st in (200, 201) else 1
        dst, _ = call("POST", "/actions/workflows/ala-ras-kol-daqiqa.yml/dispatches", token,
                      {"ref": BRANCH})
        print("dispatch: %s (مفيش مسار بيشغّل الـpush trigger ومش سجل · مفيش تشغيل شغال)"
              % ("ok" if dst == 204 else "FAILED %s" % dst))
    return 0 if st in (200, 201) else 1



def drift():
    """اللي اتغيّر على الفرع ومش إحنا اللي غيّرناه.

    البصمات اللي سجلناها في data/push-state.json بتتقارن بالشجرة البعيدة. أي ملف بصمته اتغيرت
    ومش من كتابتنا = شغل الوكيل التاني: بنسيبه في حاله، ومش بنعيد كتابته.
    """
    token = open(os.environ["ALA_TOKEN_FILE"], encoding="utf-8").read().strip()
    state_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "data", "push-state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}
    mine = state.get("files") or {}
    st, ref = call("GET", "/git/ref/heads/" + BRANCH, token)
    if st != 200:
        print("ref read failed", st, ref.get("message"))
        return 1
    st, commit = call("GET", "/git/commits/" + ref["object"]["sha"], token)
    st, tree = call("GET", "/git/trees/%s?recursive=1" % commit["tree"]["sha"], token)
    if st != 200:
        print("tree read failed", st, tree.get("message"))
        return 1
    remote = {e["path"]: e["sha"] for e in tree.get("tree") or [] if e.get("type") == "blob"}
    theirs = [p for p, sha in mine.items() if p in remote and remote[p] != sha]
    gone = [p for p in mine if p not in remote]
    print("their_edits=%d ours_missing=%d" % (len(theirs), len(gone)))
    for p in sorted(theirs):
        print("  theirs %s" % p)
    for p in sorted(gone):
        print("  gone   %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
