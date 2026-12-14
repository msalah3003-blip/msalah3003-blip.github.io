#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""شاشة المال: إصلاحات المحتوى الخمسة (بلا أي تغيير في الشكل أو الترتيب).

1. كارت «مسارات الدفع لمصر»: شيل تاريخ «آخر تحقق» الثابت. الشاشة تقول «ملاحظة ثابتة — مش متحققة آليًا».
2. Gumroad: الصيغة الأدق (الحد الأدنى للسحب المجدول) + لينك التوثيق الرسمي في نفس الكارت.
3. صف لكل منصة في sources[] مش موجودة في accounts[] (يوتيوب «مش مقيس» يبان).
4. stateText يظهر دايمًا على صف الحساب.
5. فرّق بين «آخر قراءة للحساب» و«حالة الأرباح» بدل جملتين متناقضتين.

كل استبدال مؤكَّد بعدّه؛ لو أي واحد مالقيش عدده المتوقع السكربت يقف قبل ما يكتب.
"""
import io, sys

P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
orig = s

def sub(old, new, expect):
    global s
    n = s.count(old)
    assert n == expect, 'expected %d got %d for: %s' % (expect, n, old[:60])
    s = s.replace(old, new)
    print('ok  x%d  %s' % (expect, old[:50].replace('\n', ' ')))

# 1. التاريخ الثابت في كارت مسارات الدفع
sub('حالة مسجّلة، مش قراءة حيّة — آخر تحقق ١٤ ديسمبر ٢٠٢٦',
    'ملاحظة ثابتة — مش متحققة آليًا',
    2)

# 2. Gumroad: الصيغة الأدق
sub("['Gumroad','بيدفع لمصر بالجنيه — حد أدنى 100 دولار','c-ok']",
    "['Gumroad','بيدفع لمصر بالجنيه — 100 دولار حد أدنى للسحب المجدول، ومفيش حد أدنى للسحب الفوري','c-ok']",
    2)

# 2b. لينك التوثيق الرسمي في نفس الكارت (بعد سطر الملاحظة) — في النسختين (template + concat)
LINK = '<div class="mut" style="font-size:11px;margin-bottom:6px"><a href="https://gumroad.com/help/article/13-getting-paid" target="_blank" rel="noopener">توثيق Gumroad: الدول والعملات والحد الأدنى</a></div>'
NOTE = '<div class="mut" style="font-size:12px;margin-bottom:6px">ملاحظة ثابتة — مش متحققة آليًا</div>'
sub(NOTE + '${', NOTE + LINK + '${', 1)
sub(NOTE + "'+rows", NOTE + LINK + "'+rows", 1)

# 3. صف لكل منصة في sources[] مش موجودة في accounts[]
sub("""const nodes=f.accounts.map(a=>Object.assign({kind:'account'},a));""",
    """const nodes=f.accounts.map(a=>Object.assign({kind:'account'},a));
   const _have={};(f.accounts||[]).forEach(a=>{if(a&&a.platform)_have[a.platform]=1;});
   (f.sources||[]).forEach(s=>{if(!s||!s.platform||_have[s.platform])return;
     nodes.push({kind:'account',platform:s.platform,name:({youtube:'يوتيوب',adsense:'أدسنس',adsterra:'أدسترّا'})[s.platform]||s.platform,
       state:s.state||'مش مقيس',stateText:(s.state||'مش مقيس')+' — مفيش قراءة مسجّلة',read_at:s.last_read||null,figure_available:false});});""",
    1)

# 4 + 5. سطر القراءة وسطر حالة الأرباح
sub("""${read?('قُرئ من الحساب '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):('مفيش قراءة: '+esc(why))}""",
    """${read?('آخر قراءة للحساب: '+eaDT(read)+(hrs==null?'':(hrs<1?' · الآن':' · قبل '+Number(Math.round(hrs)).toLocaleString('en-US')+' ساعة'))):'مفيش قراءة للحساب'}""",
    1)

sub("""<div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
    """<div class="mut" style="margin-top:2px">${has?'الأرباح: مقروءة من الحساب':'الأرباح: '+esc(why)}</div><div class="mut" style="font-size:11.5px;margin-top:2px">المصدر: ${esc(x.platform||x.name||'')}""",
    1)

assert s != orig
io.open(P, 'w', encoding='utf-8').write(s)
print('written %s  (%d -> %d chars)' % (P, len(orig), len(s)))
for k in ['آخر تحقق ١٤ ديسمبر', 'قُرئ من الحساب', 'ملاحظة ثابتة — مش متحققة آليًا', 'الأرباح: ', 'للسحب الفوري']:
    print('  %-40s %d' % (k, s.count(k)))
