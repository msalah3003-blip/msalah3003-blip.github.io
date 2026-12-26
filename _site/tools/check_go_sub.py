#!/usr/bin/env python3
"""فحص صفحات /go/sub/<slug>/ — الوجهة والـcanonical ومفتاح العدّاد وأثر القالب.

كل صفحة لازم:
  1. تحوّل على قناة الوجهة المتوقعة في EXPECTED (وبـsub_confirmation=1).
  2. لو فيه canonical، يشاور على نفس الصفحة مش على صفحة تانية.
  3. مفتاح العدّاد `sub-<slug>` بتاعها، مش مفتاح صفحة تانية.
  4. العنوان والاسم مفيهمش أثر قالب زي «(channel)» أو «(alaamaq)».

السبب: ٣ صفحات اتولدت من قالب الأعماق والاستبدال ما طابقش الهاندل، والتسعة
اللي بعدهم ورّثوا أثر القالب في العنوان. الحجم مش دليل — الفحص بيقارن النص.

  python3 tools/check_go_sub.py
"""
import os
import re
import sys

HOST = os.environ.get('SITE_HOST', 'msalah3003-blip.github.io')

EXPECTED = {
    "alaamaqar": "@AlAamaqAR",
    "qasasalanbiyabildalil": "@QasasAlAnbiyaBilDalil",
    "alfiqhbildalil": "@AlFiqhBilDalil",
    "waraqatnahw": "@waraqat_nahw",
    "efhamelkora": "@efham-elkora",
    "behaviorlabar": "@behaviorlab_ar",
    "alamalhayawanbilarabi": "@AlamAlHayawanBilArabi",
    "alamalquloob": "@AlamAlQuloob",
    "alaqeedahbildalil": "@AlAqeedahBilDalil",
    "architectureengineer": "@ArchitectureEngineer",
    "atlaswaterar": "@AtlasWaterAR",
    "cairo-online": "channel/UCLhKW7lh5FMIum6b0m42J3g",
    "die-welt-der-zukunft": "channel/UC8IczfO4iR8ExdMYZdBfz2A",
    "el-mundo-del-futuro": "channel/UCg4XKiWq6ejDjoOROp4GXEA",
    "englishbelarabiyy": "@EnglishBelArabiyy",
    "gelecegin-dunyasi": "channel/UCho-X62KTMBjgv2keEHR2yg",
    "ghumoodwaloghz": "@GhumoodWaLoghz",
    "hekayatalnojoom": "@HekayatAlNojoom",
    "le-monde-du-futur": "channel/UCKvRK5kjgwOeOmotrvCTLWg",
    "lemazanansa": "@LemazaNansa",
    "loadlogicstudio": "@LoadLogicStudio",
    "mapevidencefiles": "@MapEvidenceFiles",
    "mostaqbal3alam": "@Mostaqbal3alam",
    "riyadhmovesar": "@RiyadhMovesAR",
    "sharhbebasata": "@SharhBebasata",
    "tarikhhikaya": "@TarikhHikaya",
    "theworldexplainedar": "@TheWorldExplainedAr",
    "ulumbasitascience": "@UlumBasitaScience",
}


def main():
    base = os.path.join('go', 'sub')
    if not os.path.isdir(base):
        print('::error::go/sub مش موجود'); return 1
    found = sorted(d for d in os.listdir(base) if os.path.isfile(os.path.join(base, d, 'index.html')))
    bad = []
    for slug in found:
        body = open(os.path.join(base, slug, 'index.html'), encoding='utf-8', errors='replace').read()
        problems = []
        want = EXPECTED.get(slug)
        m = re.search(r"location\.replace\('(https://www\.youtube\.com/[^']+)'\)", body)
        if not m:
            problems.append('مفيش تحويل')
        else:
            target = m.group(1)
            if 'sub_confirmation=1' not in target:
                problems.append('التحويل بلا sub_confirmation')
            if want and ('youtube.com/' + want) not in target:
                problems.append('الوجهة غلط: %s' % target.replace('https://www.youtube.com/', ''))
        can = re.search(r'rel="canonical" href="([^"]*)"', body)
        if can and can.group(1).rstrip('/') != ('https://%s/go/sub/%s' % (HOST, slug)):
            problems.append('canonical مشاور على %s' % can.group(1))
        if ('/hit/oneworld-evo/sub-%s' % slug) not in body:
            problems.append('مفتاح العدّاد مش sub-%s' % slug)
        title = re.search(r'<title>([^<]*)</title>', body)
        name = re.search(r'font-weight:900">([^<]*)</p>', body)
        for label, val in (('العنوان', title.group(1) if title else ''),
                           ('الاسم', name.group(1) if name else '')):
            if re.search(r'\([^)]*\)', val):
                problems.append('%s فيه أثر قالب: %s' % (label, val))
        if problems:
            bad.append(slug)
            print('%-24s X %s' % (slug, ' / '.join(problems)))
        else:
            print('%-24s OK' % slug)
    missing = sorted(set(EXPECTED) - set(found))
    for s in missing:
        print('%-24s X متوقعة ومش موجودة' % s); bad.append(s)
    print('\n%d/%d صح' % (len(found) - len([b for b in bad if b in found]), len(found)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
