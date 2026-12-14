#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""حلقة نتيجة الطلبات — استثناء واحد صغير، والباقي زي ما هو (قرار 13 ديسمبر).

المطلوب من محمد (15 ديسمبر):
1. `pubOnce` تسمح بـ**رابط واحد** بس خارج الـbundle: ملف حالات الطلبات. أي رابط تاني على الموقع
   يفضل `not-bundled`، والفيدات تفضل مدمجة.
2. `REQ_FILE` يبقى رابط مطلق.
3. الفشل صامت: لو الشبكة وقعت أو الملف مش موجود، الشاشة تفضل بحالتها المحلية ومفيش رسالة خطأ.
4. مهلة قصيرة (4 ثواني)، وقراءة واحدة عند فتح الشاشة — مفيش إعادة في الخلفية.
"""
import io

P = 'android/app/src/main/assets/index.html'
s = io.open(P, encoding='utf-8').read()
orig = s

URL = 'https://msalah3003-blip.github.io/empire-app/data/requests-8b1f2c6d9e4a7053.json'


def sub(old, new, expect):
    global s
    n = s.count(old)
    assert n == expect, 'expected %d got %d for: %s' % (expect, n, old[:70])
    s = s.replace(old, new)
    print('ok  x%d  %s' % (expect, old[:64].replace('\n', ' ')))


if 'REQ_FILE=\'%s\'' % URL in s:
    print('already applied, skipping')
else:
    # 2. المسار المطلق
    sub("REQ_FILE='appdata/data/requests-8b1f2c6d9e4a7053.json';",
        "REQ_FILE='%s';" % URL,
        1)

    # 1. استثناء واحد: المسار ده بالذات ما يتعاملش كـnot-bundled
    sub("""  if(/msalah3003-blip\\.github\\.io|oneworld|workers\\.dev|files\\.instinct\\.com/.test(String(url||'')))""",
        """  if(/msalah3003-blip\\.github\\.io|oneworld|workers\\.dev|files\\.instinct\\.com/.test(String(url||'')) && String(url||'').split('?')[0]!==REQ_FILE)""",
        1)

    # 3 + 4. قراءة واحدة بمهلة 4 ثواني، والفشل صامت (null => reqSync يرجّع false والشاشة تفضل زي ما هي)
    sub("""try{if(window.Android&&Android.pub)f=await pubGet(REQ_FILE+'?t='+Date.now());}catch(e){f=null;}""",
        """try{if(window.Android&&Android.pub){const rr=await pubOnce(REQ_FILE+'?t='+Date.now(),4000);f=(rr&&rr.ok)?rr.data:null;}}catch(e){f=null;}""",
        1)

if s != orig:
    io.open(P, 'w', encoding='utf-8').write(s)
    print('written %s (%d -> %d chars)' % (P, len(orig), len(s)))
else:
    print('nothing to change')

for k in [URL, '!==REQ_FILE', 'pubOnce(REQ_FILE', 'appdata/data/requests']:
    print('  %-58s %d' % (k[:56], s.count(k)))
