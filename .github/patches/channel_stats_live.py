#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""أرقام القنوات من الشبكة بدل النسخة المدمجة.

قبل كده: `bundledFor` كان بيرجّع نسخة channel-stats المدمجة في التطبيق قبل أي محاولة شبكة،
فأرقام القنوات كانت متجمدة على وقت البناء مهما اتحدث الملف المنشور.

بعد كده: أي قراءة لـ channel-stats بتحاول الشبكة الأول (خط الإنتاج بيدفع
empire-app/data/channel-stats.json على Pages)، ولو فشلت بترجع للنسخة المدمجة وتقول إنها مدمجة.
وكل صف بيعرض subscribers_read_at بتاعه، والصف اللي عليه stale: true بيتكتب جنبه «قراءة قديمة».

آمن لو اتشغّل أكتر من مرة.
"""
import io

P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
orig = s


def sub(old, new, n=1):
    global s
    assert s.count(old) >= 1, 'not found: ' + old[:60]
    s = s.replace(old, new, n)
    print('ok  x%d  %s' % (n, old[:60]))


if 'const CH_LIVE=' in s:
    print('already applied, skipping')
else:
    sub("function pubOnce(url,ms){",
        """/* 15 Dec: أرقام القنوات بتتقرا من الشبكة الأول - خط الإنتاج بيدفع channel-stats.json على Pages،
   والنسخة المدمجة fallback لو الشبكة مش متاحة. الأرقام بتتحدث من غير build جديد. */
const CH_LIVE='https://msalah3003-blip.github.io/empire-app/data/channel-stats.json';
function pubOnce(url,ms){
  const _k=(String(url||'').match(/\\/([a-z0-9-]+)\\.json(?:\\?|$)/i)||[])[1];
  if(_k!=='channel-stats')return pubNetRaw(url,ms);
  return pubNetRaw(CH_LIVE+(CH_LIVE.indexOf('?')<0?'?':'&')+'_r='+Date.now(),ms,true).then(function(r){
    if(r&&r.ok&&r.data&&Array.isArray(r.data.channels)){r.live=true;return r;}
    const b=(typeof BUNDLED!=='undefined')?BUNDLED['channel-stats']:null;
    if(!b)return r;
    return {ok:true,status:200,data:b,body:'',why:'',bundled:true,netfail:(r&&(r.why||r.status))||'unknown'};
  });
}
function pubNetRaw(url,ms,noBundle){""")
    sub("  const bd=bundledFor(url);", "  const bd=noBundle?null:bundledFor(url);")
    sub("String(url||'').split('?')[0]!==REQ_FILE)",
        "String(url||'').split('?')[0]!==REQ_FILE && String(url||'').split('?')[0]!==CH_LIVE)")

    # شاشة القنوات: نعرف إذا كنا على النسخة المدمجة، ونعرض تاريخ قراءة المشتركين وحالة القدم
    sub("""async function chFromFeed(){
  let F=null,err='';""",
        """async function chFromFeed(){
  let F=null,err='',R=null;""")
    sub("if(r&&r.ok&&r.data)F=r.data;else err=NET_DOWN;",
        "R=r;if(r&&r.ok&&r.data)F=r.data;else err=NET_DOWN;")
    sub("""آخر قراءة '+esc(eaDT(F.generated_at))+' · '+esc(qAge(F.generated_at))+'.</div></div>'+""",
        """آخر قراءة '+esc(eaDT(F.generated_at))+' · '+esc(qAge(F.generated_at))+'.</div>'+
    ((R&&R.bundled)?'<div class="mut" style="margin-top:4px;font-size:12px;color:var(--warn)">نسخة مدمجة في التطبيق — الشبكة مش متاحة دلوقتي</div>':'')+
    ((typeof F.stale_channels==='number'&&F.stale_channels>0)?'<div class="mut" style="margin-top:4px;font-size:12px">'+ppN(F.stale_channels)+' قناة قراءتها قديمة — الرقم بتاعها مش من القراية دي</div>':'')+'</div>'+""")
    sub("""'<div class="mut" style="margin-top:6px;font-size:11px">قراءة '+esc(eaDT(x.read_at||F.generated_at))+(x.source?' · '+esc(String(x.source)):'')+'</div></div>';}).join('');""",
        """'<div class="mut" style="margin-top:6px;font-size:11px">قراءة '+esc(eaDT(x.subscribers_read_at||x.read_at||F.generated_at))+(x.stale?' · <b style="color:var(--warn)">قراءة قديمة</b>':'')+(x.source?' · '+esc(String(x.source)):'')+'</div></div>';}).join('');""")

if s != orig:
    io.open(P, 'w', encoding='utf-8').write(s)
    print('written %s (%d -> %d chars)' % (P, len(orig), len(s)))
else:
    print('nothing to change')

for k in ['const CH_LIVE=', 'pubNetRaw(', 'R&&R.bundled', 'stale_channels', 'قراءة قديمة',
          'subscribers_read_at||x.read_at']:
    print('  %-30s %d' % (k, s.count(k)))
