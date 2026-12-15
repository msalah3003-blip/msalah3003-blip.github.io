#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""شاشة المال (VIEWS.ea) — إصلاحات المحتوى الخمسة، بلا أي تغيير في الشكل أو الترتيب.

المرحلة 1 — النصوص:
  1. كارت «مسارات الدفع لمصر» كان فيه تاريخ ثابت «آخر تحقق ١٤ ديسمبر ٢٠٢٦» هيفضل يدّعي تحقق
     مش حاصل. بقى «ملاحظة ثابتة — مش متحققة آليًا»، ومن غير أي تاريخ في الكود.
  2. Gumroad بعد قراءة التوثيق الرسمي (مصر = EGP، والحد الأدنى 100 دولار للسحب المجدول، والفوري
     من غير حد أدنى) + لينك التوثيق في نفس الكارت.
  3. «قُرئ من الحساب» بقت «آخر قراءة للحساب»، وحالة الأرباح في سطر مستقل.

المرحلة 2 — الصفوف:
  4. `eaMapFeed` كان بيبني الصف من غير `stateText`، فـ«payout معلوماته ناقصة» (أدسترّا) و
     «0 جاهز · 29 قيد التجهيز» (أدسنس) كانوا بيضيعوا.
  5. أي منصة في `sources[]` مالهاش حساب (يوتيوب «مش مقيس») بقى ليها صف.
  6. نص سبب الصف كان بيتطبع مرتين في نفس الكارت — بقى مرة واحدة.

السكربت آمن لو اتشغّل أكتر من مرة: كل مرحلة بتتخطى لو علامتها موجودة.
"""
import io

P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
orig = s


def sub(old, new, expect):
    global s
    n = s.count(old)
    assert n == expect, 'expected %d got %d for: %s' % (expect, n, old[:70])
    s = s.replace(old, new)
    print('ok  x%d  %s' % (expect, old[:60].replace('\n', ' ')))


# ---------------------------------------------------------------- المرحلة 1
if 'ملاحظة ثابتة — مش متحققة آليًا' in s and 'آخر تحقق ١٤ ديسمبر' not in s:
    print('phase 1 already applied, skipping')
else:
    sub('حالة مسجّلة، مش قراءة حيّة — آخر تحقق ١٤ ديسمبر ٢٠٢٦',
        'ملاحظة ثابتة — مش متحققة آليًا',
        2)
    sub("['Gumroad','بيدفع لمصر بالجنيه — حد أدنى 100 دولار','c-ok']",
        "['Gumroad','بيدفع لمصر بالجنيه — 100 دولار حد أدنى للسحب المجدول، ومفيش حد أدنى للسحب الفوري','c-ok']",
        2)
    LINK = ('<div class="mut" style="font-size:11px;margin-bottom:6px"><a href='
            '"https://gumroad.com/help/article/13-getting-paid" target="_blank" rel="noopener">'
            'توثيق Gumroad: الدول والعملات والحد الأدنى</a></div>')
    NOTE = '<div class="mut" style="font-size:12px;margin-bottom:6px">ملاحظة ثابتة — مش متحققة آليًا</div>'
    sub(NOTE + '${', NOTE + LINK + '${', 1)
    sub(NOTE + "'+rows", NOTE + LINK + "'+rows", 1)
    sub("""${read?('قُرئ من الحساب '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):('مفيش قراءة: '+esc(why))}""",
        """${read?('آخر قراءة للحساب: '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):'مفيش قراءة للحساب'}""",
        1)
    sub("""<div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
        """<div class="mut" style="margin-top:2px">${has?'الأرباح: مقروءة من الحساب':'الأرباح: '+esc(why)}</div><div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
        1)

# ---------------------------------------------------------------- المرحلة 2
if 'stateText:String(a.stateText' in s:
    print('phase 2 already applied, skipping')
else:
    sub("state:a.state,reason:'',",
        "state:a.state,stateText:String(a.stateText||''),reason:'',",
        1)
    sub("""  return {generated_at:m.generated_at,accounts:mapped,""",
        """  const _have={};mapped.forEach(function(a){if(a&&a.platform)_have[a.platform]=1;});
  (Array.isArray(m.sources)?m.sources:[]).forEach(function(x){
    if(!x||!x.platform||_have[x.platform])return;
    const nm=({youtube:'يوتيوب',adsense:'أدسنس',adsterra:'أدسترّا'})[x.platform]||x.platform;
    const st=String(x.state||'مش مقيس');
    mapped.push({id:'src-'+x.platform,platform:x.platform,name:nm,url:'',state:st,
      stateText:st+' — مفيش قراءة مسجّلة',reason:'',read_at:x.last_read||null,available:false,
      site:'',amount:null,currency:'',period:'',figure_date:''});
  });
  return {generated_at:m.generated_at,accounts:mapped,""",
        1)
    sub("""${(has?why0:why)?`<div class="mut" style="margin-top:6px;line-height:1.9">${esc(has?why0:why)}</div>`:''}""",
        """${(has&&why0)?`<div class="mut" style="margin-top:6px;line-height:1.9">${esc(why0)}</div>`:''}""",
        1)

# ---------------------------------------------------------------- المرحلة 3
# صف مفيهوش دخل: «مفيش دخل لحد [تاريخ القراءة]» بدل الشرطة. الشرطة من غير تاريخ مش معلومة.
if 'مفيش دخل لحد' in s:
    print('phase 3 already applied, skipping')
else:
    sub("""'<span class="mut" style="font-size:15px" title="لم يرجع السحب برقم، وليست صفرا">—</span>'""",
        """(read?'<span class="mut" style="font-size:13px">مفيش دخل لحد '+eaDT(read)+'</span>':'<span class="mut" style="font-size:15px" title="لم يرجع السحب برقم، وليست صفرا">—</span>')""",
        1)

# ---------------------------------------------------------------- المرحلة 4
# سطر واحد بس: المبالغ بتتبعت لمحمد على تليجرام، والمسار العام مبيحملش أرقام (قراره).
if 'المسار العام مبيحملش أرقام' in s:
    print('phase 4 already applied, skipping')
else:
    sub("""المسار <bdi dir="ltr">/api/ctl/earnings/money</bdi> مصدر قديم مش مستخدم ومش بيتقرأ من هنا.""",
        """المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        1)

# ---------------------------------------------------------------- المرحلة 5
# سطر المصدر من غير اسم ملف خام: «التحديث اليومي المنشور» بدل مسار earnings-....json (قرار محمد).
if 'التحديث اليومي المنشور' in s:
    print('phase 5 already applied, skipping')
else:
    sub("""مصدر الأرقام: الفيد المنشور <bdi dir="ltr">'+esc(EA_FEED)+'</bdi>. المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        """مصدر الأرقام: التحديث اليومي المنشور. المبالغ بتتبعتلك على تليجرام — المسار العام مبيحملش أرقام.""",
        1)

if s != orig:
    io.open(P, 'w', encoding='utf-8').write(s)
    print('written %s (%d -> %d chars)' % (P, len(orig), len(s)))
else:
    print('nothing to change')

for k in ['آخر تحقق ١٤ ديسمبر', 'قُرئ من الحساب', 'ملاحظة ثابتة — مش متحققة آليًا',
          'stateText:String(a.stateText', 'src-', 'has&&why0', '13-getting-paid',
          'المسار العام مبيحملش أرقام', 'التحديث اليومي المنشور']:
    print('  %-34s %d' % (k, s.count(k)))
