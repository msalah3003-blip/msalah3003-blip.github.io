#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add the manual-queue screen (VIEWS.qm) and its entry in «المزيد».

Why a script: android/app/src/main/assets/index.html is 1.9 MB, so the change is applied by a
reviewed, idempotent patch instead of by hand.

What it adds, and nothing else:
  * VIEWS.qm — one card per platform, shaped the way that platform takes the text
    (reddit: question title + link; medium: title, the line under it, first paragraph;
     rumble: title + description), with a copy button on every field.
  * MORE.push(['qm', ...]) + TITLE.qm — the screen is reachable from «المزيد».

The screen reads the same manual shard the queue already reads (Q_DIR + 'queue-manual.json'),
written by empire-app/tools/build_queue_manual.py from posts that are already published. It
invents nothing: a field the file does not carry says «غير متاح», and a file that does not arrive
is named as not arrived. Nothing here publishes to any platform.
"""
from pathlib import Path
import sys

TARGET = Path('android/app/src/main/assets/index.html')

JS = r'''/* 2.7.2: الطابور اليدوي — صف لكل منصة بشكلها، والنص جاهز للّصق بإيد محمد.
   المنصات دي مالهاش نشر تلقائي: ريديت محجوب من الشبكة، وميديوم ورامبل مفيش لهم واجهة برمجية.
   الشاشة بتقرا نفس شارد الطابور (manual) اللي بيكتبه build_queue_manual.py من منشور منشور فعلًا،
   وبتعرض اللي فيه بالحرف. الحقل الناقص بيقول ناقص، والملف اللي مجاش بيقول مجاش. */
const QM_FIELDS={reddit:[['title','عنوان السؤال'],['link','الرابط']],
  medium:[['title','العنوان'],['sub','السطر تحته'],['para','الفقرة الأولى']],
  rumble:[['title','العنوان'],['body','الوصف']]};
function qmParts(a){
  const body=String((a&&a.body)||''),lines=body.split('\n').map(function(x){return x.trim();}).filter(Boolean);
  return {title:String((a&&a.title)||''),link:String((a&&a.link)||''),body:body,sub:lines[0]||'',para:lines.slice(1).join('\n\n')};
}
function qmRow(a){
  const p=String((a&&a.platform)||''),P=qmParts(a);
  const F=QM_FIELDS[p]||[['title','العنوان'],['body','النص'],['link','الرابط']];
  const CU=function(t){return 'data-uc="'+encodeURIComponent(String(t||''))+'"';};
  const hrs=eaH(a&&a.read_at),lim=Number(a&&a.stale_after_minutes)||1440;
  const stale=(hrs==null)||(hrs*60>lim);
  let h='<div class="card" id="qm-'+(p||'row')+'"><div class="row" style="align-items:flex-start"><b style="flex:1;font-size:15px">'+esc((a&&a.name)||Q_PLAT[p]||p||'منصة')+'</b><span class="chip c-warn" style="flex:none">بإيدك</span></div>'+
    '<div class="mut" style="font-size:12px;margin-top:2px">'+((a&&a.read_at)?('النص ده اتقرأ من منشور منشور · '+esc(eaDT(a.read_at))+' ('+qAge(a.read_at)+')'):'الملف مش كاتب وقت قراءة للصف ده، فمش هأكد إنه لسه جديد')+'</div>';
  if(stale)h+='<div class="mut" style="font-size:12px;margin-top:4px;color:var(--warn)">الصف ده قديم عن عادته، فتأكد إن المنشور لسه مناسب قبل ما تلصق.</div>';
  F.forEach(function(f){
    const v=P[f[0]];
    h+='<div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--line,#263348)"><div class="mut" style="font-size:11px">'+esc(f[1])+'</div>';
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
VIEWS.qm=async()=>{
  let F=null,cached=false;
  try{const r=await queueData('manual');if(r&&Array.isArray(r.accounts))F=r;}catch(e){}
  if(!F){try{const c=JSON.parse(localStorage.qmc||'null');if(c&&c.d&&Array.isArray(c.d.accounts)){F=c.d;cached=true;}}catch(e){}}
  if(F&&!cached){try{localStorage.qmc=JSON.stringify({d:F,t:Date.now()});}catch(e){}}
  if(!F)return '<div class="card" style="border-color:var(--bad)"><b style="color:var(--bad)">ملف الطابور اليدوي ما وصلش</b><div class="mut" style="margin-top:6px;line-height:1.9">ومفيش نسخة محفوظة على الجهاز كمان، فمش هعرض صفوف من عندي.</div><div style="margin-top:10px"><button class="btn ghost" onclick="render()">إعادة المحاولة</button></div></div>';
  const A=F.accounts.slice(),gen=F.generated_at||null;
  let h='<div class="card"><div class="row"><b style="flex:1;font-size:16px">الطابور اليدوي</b><span class="chip c-warn">'+A.length.toLocaleString('en-US')+'</span></div>'+
    '<div class="mut" style="margin-top:6px;line-height:1.9">كل صف مبني على منشور منشور فعلًا، وبشكل المنصة نفسها. النشر بإيدك: ريديت محجوب من الشبكة، وميديوم ورامبل مفيش لهم واجهة برمجية، فمفيش نشر تلقائي هنا.</div>'+
    '<div class="mut" style="margin-top:6px">'+((gen)?('الملف اتكتب '+esc(eaDT(gen))+' · '+qAge(gen)):'الملف بلا وقت كتابة، فمش هأقدم زمنه')+((cached)?' · النسخة دي محفوظة على الجهاز':'')+'</div></div>';
  if(!A.length)return h+'<div class="card mut" style="text-align:center;line-height:1.9">الملف وصل لكنه فاضي، ومش هأضيف صفوف من عندي.</div>';
  return h+A.map(qmRow).join('')+'<div style="height:90px"></div>';
};
'''

ANCHOR_VIEW = "/* 2.6.56: العروض"
ANCHOR_PUSH = "MORE.push(['q','list','الطابور','c-ok']);TITLE.q='الطابور';"
PUSH_ADD = "\nMORE.push(['qm','send','الطابور اليدوي','c-warn']);TITLE.qm='الطابور اليدوي';"


def main():
    if not TARGET.is_file():
        print('missing target', TARGET)
        return 2
    s = TARGET.read_text(encoding='utf-8')
    if 'VIEWS.qm=' in s:
        print('already applied')
        return 0
    if s.count(ANCHOR_VIEW) != 1:
        print('view anchor not unique:', s.count(ANCHOR_VIEW))
        return 3
    if s.count(ANCHOR_PUSH) != 1:
        print('push anchor not unique:', s.count(ANCHOR_PUSH))
        return 4
    s = s.replace(ANCHOR_VIEW, JS + ANCHOR_VIEW, 1)
    s = s.replace(ANCHOR_PUSH, ANCHOR_PUSH + PUSH_ADD, 1)
    TARGET.write_text(s, encoding='utf-8')

    check = TARGET.read_text(encoding='utf-8')
    need = ['VIEWS.qm=', 'QM_FIELDS', 'id="qm-', "TITLE.qm='الطابور اليدوي'",
            "MORE.push(['qm','send'"]
    for n in need:
        if n not in check:
            print('assertion failed:', n)
            return 5
    print('patched: VIEWS.qm + More entry')
    return 0


if __name__ == '__main__':
    sys.exit(main())
