#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blogger_precheck.py — بوّابة قبل أي نشر على بلوجر: عنوان موجود، ومفيش ضجيج في الـpayload.

    python3 tools/blogger_precheck.py --title-file /tmp/t.txt --html-file /tmp/b.html

main، ٢/١ ١٥:٣٠: «القاعدة اللي قررتها صح — ref العنوان فاضي = مفيش نشر — اكتبها في الكود
كـgate مش في النص بس.» الحادثة اللي ورا القاعدة: بوست زلزال جاوا اتنشر بعنوان فاضي
(blog-post_133) لأن خطوة كتابة العنوان اتخطّت لما الـref رجع فاضي، والضغط على «نشر»
حصل من غير تحقق.

البوّابة بتفشل (كود ١) في تلات حالات:
  ١) ملف العنوان فاضي أو كله مسافات.
  ٢) الـpayload فيه أكتر من ١٠ لينك فاضي `<a ...></a>` (بلوجر بيحوّل السطور الطويلة في
     القوايم لروابط فاضية، وده اللي اتنشر كضجيج قبل كده).
  ٣) الـpayload أقصر من ٣٠٠ حرف (يعني المتن ما اتكتبش).
وبتطبع عدّادين دايماً: anchors و empty، عشان الرقم يبقى مقيس مش مفترض.
"""
import argparse
import re
import sys

MAX_EMPTY_ANCHORS = 10
MIN_HTML = 300


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--title-file', required=True)
    ap.add_argument('--html-file', required=True)
    args = ap.parse_args()

    title = open(args.title_file, encoding='utf-8').read().strip()
    html = open(args.html_file, encoding='utf-8').read()

    empty = len(re.findall(r'<a[^>]*></a>', html))
    anchors = html.count('<a ')
    print('precheck: title=%d حرف · html=%d بايت · anchors=%d · empty=%d'
          % (len(title), len(html), anchors, empty))

    if not title:
        sys.exit('BLOGGER PRECHECK FAIL: العنوان فاضي — مفيش نشر. (زلزال جاوا ٢/١ اتنشر '
                 'بعنوان فاضي بالطريقة دي، والقاعدة اتكتبت هنا عشان ما تتكررش.)')
    if len(html) < MIN_HTML:
        sys.exit('BLOGGER PRECHECK FAIL: الـpayload %d بايت بس — المتن ما اتكتبش' % len(html))
    if empty > MAX_EMPTY_ANCHORS:
        sys.exit('BLOGGER PRECHECK FAIL: %d لينك فاضي (<a></a>) — مش بننشر ضجيج' % empty)
    print('precheck: ok')


if __name__ == '__main__':
    main()
