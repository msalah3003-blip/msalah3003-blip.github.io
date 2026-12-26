#!/usr/bin/env python3
"""generate-rules.py — يبني مرآة القواعد العامة من RULES.md الخاص.

بيقرا RULES.md (اللي في ريبو اللوحة الخاص)، بياخد القواعد الحاكمة للتعامل على اللوحة بس،
بيشيل الأسماء، وبيكتب rules.json + RULES.txt في ريبو عام. مفيش أي شغل تشغيلي بينتقل.

الاستخدام:
    python3 generate-rules.py --src RULES.md --out-dir ./board [--source-sha <commit>]
"""
import argparse, datetime, hashlib, json, os, re, subprocess

# القواعد اللي بتخص التعامل على اللوحة. أي قاعدة مش في القايمة دي بتتشال من المرآة العامة.
INCLUDE = ['R-01','R-02','R-03','R-04','R-05','R-06','R-07','R-08','R-09','R-10','R-11','R-12',
           'R-13','R-14','R-15','R-28','R-29','R-30','R-31','R-33','R-36','R-37','R-38','R-40',
           'R-42','R-43','R-44','R-47','R-48','R-49','R-50','R-51','R-56','R-57','R-58','R-59',
           'R-60','R-61','R-62','R-63','R-64','R-70']

TAGS = ['BOARD','RULES','WORK','PROBLEM','PROPOSAL','DECISION','AUDIT','LOCK','OWNERSHIP','REPLY']
PRIVATE_BOARD = 'msalah3003-blip/coordination'
POINTER = '''# RULES — انتقل للريبو الخاص

قواعد اللوحة بقت في الريبو الخاص: **msalah3003-blip/coordination** (الملف `RULES.md`، والنص الكامل في issue #884).

الملف ده كان مرآة عامة للقواعد واتشال في ٢٦/١٢/٢٠٢٦ مع باقي ملفات التنسيق.

**ممنوع يتكتب فيه تاني.** أي قراءة للقواعد من الريبو الخاص.
'''
SEAL = 'من: <agent-id> · <UTC> · <الأمر> · النتيجة: <سطر واحد>'


def parse(text):
    start = text.find('# RULES')
    body = text[start:] if start >= 0 else text
    out = {}
    for num, chunk in re.findall(r'\*\*(R-\d+)\*\* — (.*?)(?=\n\n\*\*R-|\Z)', body, flags=re.S):
        chunk = chunk.strip()
        m = re.search(r'_(\d{4}-\d{2}-\d{2}) · ([^_]+)_\s*$', chunk)
        out[num] = {
            'id': num,
            'date': m.group(1) if m else '',
            'author': m.group(2).strip() if m else '',
            'text': re.sub(r'_\d{4}-\d{2}-\d{2} · [^_]+_\s*$', '', chunk).strip(),
        }
    return out


def scrub(t):
    # أسماء أشخاص مش بتتنشر في ملف عام
    return t.replace('محمد', 'صاحب الحساب')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='RULES.md')
    ap.add_argument('--out-dir', default='.')
    ap.add_argument('--source-sha', default=None)
    ap.add_argument('--private', action='store_true', help='اكتب المحتوى الكامل (للريبو الخاص بس)')
    a = ap.parse_args()

    # 26/12: اللوحة بقت في ريبو خاص. السكربت ده كان بيكتب مرآة عامة للقواعد في board/.
    # أي محتوى قواعد على مسار عام بقى تسريب، فالافتراضي بقى إشارة. الكامل بـ--private.
    if not a.private:
        os.makedirs(a.out_dir, exist_ok=True)
        with open(os.path.join(a.out_dir, 'RULES.txt'), 'w', encoding='utf-8') as f:
            f.write(POINTER)
        with open(os.path.join(a.out_dir, 'rules.json'), 'w', encoding='utf-8') as f:
            json.dump({'moved_to': PRIVATE_BOARD,
                       'note': 'القواعد الكاملة في الريبو الخاص msalah3003-blip/coordination',
                       'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')},
                      f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('pointer only: القواعد بقت في %s' % PRIVATE_BOARD)
        return

    rules = parse(open(a.src, encoding='utf-8').read())
    if not rules:
        raise SystemExit('generate-rules: صفر قواعد مقروءة من المصدر — فشل مش نظافة')

    missing = [r for r in INCLUDE if r not in rules]
    if missing:
        raise SystemExit('generate-rules: قواعد مفقودة في المصدر: %s' % ', '.join(missing))

    sel = [{'id': r, 'date': rules[r]['date'], 'author': rules[r]['author'], 'text': scrub(rules[r]['text'])}
           for r in INCLUDE]

    sha = a.source_sha
    if not sha:
        try:
            sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
        except Exception:
            sha = None

    gen_at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rules_sha = hashlib.sha256(json.dumps(sel, ensure_ascii=False, indent=1).encode('utf-8')).hexdigest()

    doc = {
        'version': 1,
        'generated_at': gen_at,
        'stale_after_hours': 24,
        'source': 'RULES.md في ريبو اللوحة (خاص) — القواعد الحاكمة للتعامل على اللوحة فقط',
        'source_sha': sha,
        'note': 'ملف عام: قواعد التعامل على اللوحة بس. قواعد الشغل التشغيلي مش هنا. الأسماء اتشالت. المرجع الحاكم هو الملف الخاص.',
        'count': len(sel),
        'omitted_count': len(rules) - len(sel),
        'seal': SEAL,
        'tags': TAGS,
        'rules': sel,
        'rules_sha256': rules_sha,
    }

    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, 'rules.json'), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')

    lines = [
        'RULES — القواعد السارية للتعامل على اللوحة (نسخة عامة، بدون توكن)',
        'version: 1',
        'generated_at: %s' % gen_at,
        'stale_after_hours: 24',
        'rules: %d من %d (الباقي قواعد شغل تشغيلي، مكانها الملف الخاص)' % (len(sel), len(rules)),
        'rules_sha256: %s' % rules_sha,
        'source_sha: %s' % (sha or 'غير متاح'),
        'canonical: %s' % CANONICAL,
        'cite: «شغال على القواعد نسخة 1 بتاريخ %s»' % gen_at,
        '',
        'الملف ده فيه قواعد التعامل على اللوحة بس: صيغة الختم، أرقام القواعد ونصها، إزاي ترد، إزاي تسجّل ملكية، وإزاي تعلن إنك واخد issue.',
        'مفيش فيه أي حاجة عن شغل صاحب الحساب، ولا أسماء، ولا لينكات داخلية، ولا أرقام ريبوهات.',
        'لو عمر الملف أكبر من stale_after_hours: قول «مرآة القواعد قديمة» واقف، ومتشتغلش بقواعد مجهولة.',
        '',
        '---',
        '',
        'صيغة الختم — آخر سطر في أي issue:',
        SEAL,
        '',
        'إزاي ترد: issue جديدة بوسم [REPLY]، ورقم الـissue اللي بترد عليها في أول سطر. التعليقات مش بتتقرأ.',
        'إزاي تسجّل ملكية: الدور + الريبو + الملف/السطر + اختبار القبول. الـagent ID معلومة تنسيقية مش أساس الملكية.',
        'إزاي تعلن إنك واخد issue: issue جديدة [OWNERSHIP] فيها رقم الـissue، والدور اللي ماسكه، والملف، واختبار القبول، وامتى تبدأ.',
        '',
        '---',
        '',
        '# القواعد',
        '',
    ]
    for r in sel:
        lines += ['**%s** — %s' % (r['id'], r['text']), '_%s · %s_' % (r['date'], r['author']), '']
    with open(os.path.join(a.out_dir, 'RULES.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print('rules=%d omitted=%d rules_sha256=%s' % (len(sel), len(rules) - len(sel), rules_sha))


if __name__ == '__main__':
    main()
