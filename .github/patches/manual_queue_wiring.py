#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One queue screen, eight more entries in «المزيد».

Owner's call (15 Dec): the old queue screen already exists in «المزيد», so the problem is clarity,
not a missing screen - it is solved by the name and by one screen, not by a second one. So:
  1. the separate «الطابور اليدوي» screen is removed;
  2. the manual-publishing rows inside the queue screen are drawn in each platform's own shape
     (reddit: question title + link; medium: title, the line under it, the first paragraph;
      rumble: title + description), a copy button on every field;
  3. the queue entry is named «الطابور والنشر اليدوي» so it is findable;
  4. eight screens that had no entry at all are wired in «المزيد», in the owner's order:
     bal, num, mn, vz, stg, qw, enc, vs. The villa calculator (vp) is left alone: villa work is stopped.

Idempotent: a rerun after a landed push changes nothing.
"""
from pathlib import Path
import sys

TARGET = Path('android/app/src/main/assets/index.html')

NEW_JS = r'''/* 2.7.3: صف النشر اليدوي بشكل المنصة نفسها جوه شاشة الطابور — العنوان لوحده، والسطر اللي تحته لوحده،
   والفقرة لوحدها، والوصف لوحده، وكل حقل جنبه زرار نسخ. مفيش شاشة تانية للطابور:
   المصدر واحد (شارد manual اللي بيكتبه build_queue_manual.py من منشور منشور فعلًا). */
const QM_FIELDS={reddit:[['title','عنوان السؤال'],['link','الرابط']],
  medium:[['title','العنوان'],['sub','السطر تحته'],['para','الفقرة الأولى']],
  rumble:[['title','العنوان'],['body','الوصف']]};
function qmParts(a){
  const body=String((a&&a.body)||''),lines=body.split('\n').map(function(x){return x.trim();}).filter(Boolean);
  return {title:String((a&&a.title)||''),link:String((a&&a.link)||''),body:body,sub:lines[0]||'',para:lines.slice(1).join('\n\n')};
}
function qmInner(a){
  const p=String((a&&a.platform)||''),P=qmParts(a);
  const F=QM_FIELDS[p]||[['title','العنوان'],['body','النص'],['link','الرابط']];
  const CU=function(t){return 'data-uc="'+encodeURIComponent(String(t||''))+'"';};
  const hrs=eaH(a&&a.read_at),lim=Number(a&&a.stale_after_minutes)||1440;
  const stale=(hrs==null)||(hrs*60>lim);
  let h='<div id="qm-'+(p||'row')+'" style="margin-top:10px;padding:10px;border:1px solid var(--line,#263348);border-radius:12px">'+
    '<div class="mut" style="font-size:11px">النص جاهز للّصق، والنشر بإيدك على '+esc((a&&a.name)||Q_PLAT[p]||p||'المنصة')+'.</div>'+
    '<div class="mut" style="font-size:11.5px;margin-top:2px">'+((a&&a.read_at)?('اتقرأ من منشور منشور · '+esc(eaDT(a.read_at))+' ('+qAge(a.read_at)+')'):'مفيش وقت قراءة مسجل للصف ده، فمش هأكد إنه لسه جديد')+'</div>';
  if(stale)h+='<div class="mut" style="font-size:11.5px;margin-top:4px;color:var(--warn)">الصف ده قديم عن عادته، فتأكد إن المنشور لسه مناسب قبل ما تلصق.</div>';
  F.forEach(function(f){
    const v=P[f[0]];
    h+='<div style="margin-top:9px;padding-top:9px;border-top:1px solid var(--line,#263348)"><div class="mut" style="font-size:11px">'+esc(f[1])+'</div>';
    if(!v){h+='<div class="mut" style="margin-top:4px">غير متاح: المنشور ما رجّعش الحقل ده.</div>';}
    else{
      h+='<div style="margin-top:4px;font-size:13.5px;line-height:1.9;white-space:pre-wrap;word-break:break-word">'+esc(v)+'</div>'+
         '<div class="row" style="margin-top:6px"><button class="btn ghost" style="flex:1;padding:6px" '+CU(v)+'>نسخ '+esc(f[1])+'</button></div>';
    }
    h+='</div>';
  });
  if(a&&a.source&&a.source.site)h+='<div class="mut" style="font-size:11px;margin-top:8px">المصدر: '+esc(a.source.site)+((a.source.published_at)?(' · '+esc(String(a.source.published_at))):'')+'</div>';
  return h+'</div>';
}
'''

PUSH_QM = "\nMORE.push(['qm','send','الطابور اليدوي','c-warn']);TITLE.qm='الطابور اليدوي';"

OLD_Q_PUSH = "MORE.push(['q','list','الطابور','c-ok']);TITLE.q='الطابور';"
NEW_Q_PUSH = "MORE.push(['q','list','الطابور والنشر اليدوي','c-ok']);TITLE.q='الطابور والنشر اليدوي';"

EXTRA = ("\nMORE.push(['bal','dollar','الأرصدة','c-ok'],['num','chart','الأرقام التفصيلية','c-ok'],"
         "['mn','dollar','المال لكل قسم','c-ok'],['vz','route','حالات خط الحسابات','c-pri'],"
         "['stg','clock','النشر الآلي','c-warn'],['qw','circlecheck','القواعد الثابتة','c-ok'],"
         "['enc','library','الموسوعة الهندسية','c-pri'],['vs','target','الرؤية والاستراتيجية','c-warn']);")

OLD_MANUAL_START = "  /* 2.7.1: صف النشر اليدوي"
NEW_MANUAL = "  /* 2.7.3: الصف اليدوي بشكل منصته، جوه نفس الشاشة. */\n  if(String(a.mode)==='manual')h+=qmInner(a);\n"


def main():
    s = TARGET.read_text(encoding='utf-8')
    if 'qmInner(' in s:
        print('already applied')
        return 0
    qa = s.index('/* 2.7.2: الطابور اليدوي')
    qb = s.index('/* 2.6.56: العروض', qa)
    s = s[:qa] + NEW_JS + s[qb:]
    if PUSH_QM not in s:
        print('qm push not found')
        return 3
    s = s.replace(PUSH_QM, '', 1)
    if s.count(OLD_Q_PUSH) != 1:
        print('q push count', s.count(OLD_Q_PUSH))
        return 4
    s = s.replace(OLD_Q_PUSH, NEW_Q_PUSH + EXTRA, 1)
    a = s.index(OLD_MANUAL_START)
    b = s.index('  /* 2.6.12:', a)
    s = s[:a] + NEW_MANUAL + s[b:]
    TARGET.write_text(s, encoding='utf-8')

    check = TARGET.read_text(encoding='utf-8')
    must = ['function qmInner(', "TITLE.q='الطابور والنشر اليدوي'",
            "MORE.push(['bal','dollar'", "['vs','target','الرؤية والاستراتيجية'",
            "h+=qmInner(a)", 'id="qm-']
    mustnt = ["MORE.push(['qm'", 'VIEWS.qm=', '/* 2.7.1:']
    bad = [n for n in must if n not in check] + [n for n in mustnt if n in check]
    if bad:
        print('assertion failed:', bad)
        return 5
    print('patched: one queue screen + eight More entries')
    return 0


if __name__ == '__main__':
    sys.exit(main())
