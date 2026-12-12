# -*- coding: utf-8 -*-
"""مطابقة الحزمة على المصدر الخارجي (plan.json + جدول الفتحات).

الاستخدام:
    python3 match_source.py PLAN.json OPENINGS.md REFERENCE.json OUT.csv

بيقرا أي نسخة من plan.json (بالدور الأرضي أو بالدورين)، وأي نسخة من جدول
الفتحات بنفس شكل الجداول في الماركداون، وبيطلع جدول مطابقة:
    الجدول · البند · قيمة الحزمة · الوحدة · المصدر الجديد · الحكم

الحكم واحد من: «موجود ومطابق» · «بيخالف» · «ناقص» · «—» (المصدر مش بيسرده).
مفيش رقم بيتحسب صح لمجرد إنه متسق جوه الحزمة — لازم يكون له مصدر في الملفين.
"""
import json, csv, re, sys


def load_plan(path):
    d = json.load(open(path, encoding='utf-8'))
    return {
        'version': d.get('plan_version', '?'),
        'note': d.get('plan_version_note', ''),
        'grid': d.get('grid', {}),
        'levels': d.get('levels', []),
        'stair': d.get('stair', {}),
        'floors': d.get('floors', []),
    }


def parse_openings(path):
    """يرجع (شبابيك, أبواب خارجية) كل واحدة ليستة dicts من جداول الماركداون."""
    text = open(path, encoding='utf-8').read()
    win, door = [], []
    section = None
    for line in text.splitlines():
        low = line.lower()
        if low.startswith('## windows'):
            section = 'w'
        elif low.startswith('## external doors'):
            section = 'd'
        elif line.startswith('## '):
            section = None
        elif line.startswith('|') and '---' not in line:
            cells = [c.strip() for c in line.strip('|').split('|')]
            if not cells or cells[0].lower() in ('code', ''):
                continue
            try:
                w = float(cells[4]); h = float(cells[5])
            except (IndexError, ValueError):
                continue
            rec = {'code': cells[0], 'space': cells[1] if len(cells) > 1 else '',
                   'facade': cells[2] if len(cells) > 2 else '',
                   'pos': cells[3] if len(cells) > 3 else '',
                   'w': w, 'h': h, 'area': round(w * h, 2)}
            (win if section == 'w' else door).append(rec)
    return win, door


def ref_values(path):
    r = json.load(open(path, encoding='utf-8'))
    return {x['id']: x.get('v') for x in r['values']}, len(r['values'])


def main(plan_path, open_path, ref_path, out_path):
    plan = load_plan(plan_path)
    win, door = parse_openings(open_path)
    vals, n = ref_values(ref_path)
    rows = []

    # ---------- أ) قيم المرجع ----------
    win_area = round(sum(w['area'] for w in win), 2)
    door_area = round(sum(d['area'] for d in door), 2)
    n_floors_src = len(plan['floors'])
    win_all = round(win_area * n_floors_src, 2)
    door_all = round(door_area * n_floors_src, 2)

    derived = {
        'windows.total': ('%.2f م² (×%d دور = %.2f)' % (win_area, n_floors_src, win_all), win_all),
        'windows.count': ('%d شباك (×%d = %d)' % (len(win), n_floors_src, len(win) * n_floors_src),
                          len(win) * n_floors_src),
        'doors.total': ('%.2f م² خارجي (×%d = %.2f)' % (door_area, n_floors_src, door_all), door_all),
    }
    for k, v in vals.items():
        if k in derived:
            src, expect = derived[k]
            rows.append(['أ — قيم المرجع', k, v, '', src,
                         'موجود ومطابق' if v is not None and abs(float(v) - expect) < 0.01 else 'بيخالف'])
        elif k == 'facade.gross':
            gx = plan['grid'].get('x', []); gy = plan['grid'].get('y', [])
            gross = None
            if gx and gy:
                per = 2 * ((gx[-1] - gx[0]) + (gy[-1] - gy[0]))
                gross = round(per * (plan['levels'][1] - plan['levels'][0]) * (len(plan['levels']) - 1), 2)
            rows.append(['أ — قيم المرجع', k, v, 'm²',
                         'محيط %.1f × ارتفاع × %d دور = %s' % (per, len(plan['levels']) - 1, gross) if gross else '—',
                         'موجود ومطابق' if gross and v is not None and abs(float(v) - gross) < 0.5 else 'بيخالف'])
        elif k == 'facade.net':
            if gross:
                net = round(gross - win_all - door_all, 2)
                rows.append(['أ — قيم المرجع', k, v, 'm²',
                             '%s − %.2f شبابيك − %.2f أبواب = %.2f' % (gross, win_all, door_all, net),
                             'موجود ومطابق' if v is not None and abs(float(v) - net) < 0.5 else 'بيخالف'])
            else:
                rows.append(['أ — قيم المرجع', k, v, 'm²', '—', 'ناقص'])
        else:
            rows.append(['أ — قيم المرجع', k, v, '',
                         'مفيش مقابل في المصدر (حمل/عزم/تسليح/ترخيم/إزاحة — قيمة تصميم إنشائي)', 'ناقص'])

    # ---------- ب) جدول الفتحات ----------
    for w in win:
        rows.append(['ب — جدول الفتحات', w['code'], '%.2f × %.2f' % (w['w'], w['h']), w['area'],
                     'من المصدر: %s · %s · %s' % (w['space'], w['facade'], w['pos']), '—'])
    for d in door:
        rows.append(['ب — جدول الفتحات', d['code'], '%.2f × %.2f' % (d['w'], d['h']), d['area'],
                     'من المصدر: %s · %s · %s' % (d['space'], d['facade'], d['pos']), '—'])
    rows.append(['ب — جدول الفتحات', 'إجمالي', '%d شباك + %d باب خارجي' % (len(win), len(door)),
                 round(win_area + door_area, 2), 'المصدر: %.2f م² لكل دور' % (win_area + door_area), '—'])

    # ---------- ج) الهندسة ----------
    gx = plan['grid'].get('x', []); gy = plan['grid'].get('y', [])
    if gx and gy:
        rows.append(['ج — الهندسة', 'شبكة الأعمدة', '—', '', 'x%s × y%s = %d عقدة' % (gx, gy, len(gx) * len(gy)), '—'])
    rows.append(['ج — الهندسة', 'المناسيب', '—', '', str(plan['levels']), '—'])
    st = plan['stair']
    if st:
        rows.append(['ج — الهندسة', 'السلم', '—', '',
                     '%s قائمة × %s · %s نوائم × %s · قلبة %s · عرض %s · بئر %s في %s' % (
                         st.get('risers'), st.get('riser'), st.get('goings_per_flight'), st.get('going'),
                         st.get('flight_len'), st.get('flight_width'), st.get('well_size'), st.get('well')),
                     '—'])
    for f in plan['floors']:
        tot = round(sum(s.get('area', 0) for s in f.get('spaces', [])), 2)
        rows.append(['ج — الهندسة', 'فراغات الدور %s' % f.get('level'),
                     '%d فراغ' % len(f.get('spaces', [])), tot,
                     ' · '.join(s.get('ar', s.get('id', '')) for s in f.get('spaces', [])), '—'])

    with open(out_path, 'w', encoding='utf-8-sig', newline='') as fh:
        w_ = csv.writer(fh)
        w_.writerow(['الجدول', 'البند', 'قيمة الحزمة', 'الوحدة', 'المصدر الجديد', 'الحكم'])
        w_.writerows(rows)

    import collections
    print('plan:', plan['version'], '| floors:', n_floors_src, '| values:', n)
    print('windows:', len(win), win_area, 'm² | external doors:', len(door), door_area, 'm²')
    print(dict(collections.Counter((r[0], r[5]) for r in rows)))
    print('written', out_path, len(rows), 'rows')


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
