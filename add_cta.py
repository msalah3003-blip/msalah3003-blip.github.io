import re

cta_ar = ('<p class="sub-cta" style="margin:14px 0 20px;padding:12px 16px;border:1px solid #ded5c4;'
 'border-inline-start:4px solid #9c1d15;border-radius:10px;background:#f1ece1;font-size:15px;line-height:1.8">'
 '<a href="/go/sub/" style="color:#9c1d15;font-weight:700;text-decoration:none">\u0627\u0634\u062a\u0631\u0643 \u0641\u064a \u0642\u0646\u0627\u0629 \u0645\u0646 \u0642\u0646\u0648\u0627\u062a\u0646\u0627 \u0639\u0644\u0649 \u064a\u0648\u062a\u064a\u0648\u0628</a>'
 '<span style="display:block;font-size:12px;color:#7b7266;margin-top:4px">\u0663\u0661 \u0642\u0646\u0627\u0629 \u2014 \u0627\u062e\u062a\u0627\u0631 \u0627\u0644\u0644\u064a \u064a\u0647\u0645\u0643\u060c \u0648\u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643 \u0628\u064a\u062d\u0635\u0644 \u0639\u0644\u0649 \u064a\u0648\u062a\u064a\u0648\u0628 \u0645\u0628\u0627\u0634\u0631\u0629.</span></p>')

cta_en = ('<p class="sub-cta" style="margin:14px 0 20px;padding:12px 16px;border:1px solid #ded5c4;'
 'border-inline-start:4px solid #9c1d15;border-radius:10px;background:#f1ece1;font-size:15px;line-height:1.8">'
 '<a href="/go/sub/" style="color:#9c1d15;font-weight:700;text-decoration:none">Subscribe on YouTube \u2014 \u0627\u0634\u062a\u0631\u0643 \u0641\u064a \u0642\u0646\u0627\u0629</a>'
 '<span style="display:block;font-size:12px;color:#7b7266;margin-top:4px">31 channels \u00b7 the subscription completes on YouTube.</span></p>')

for f, anchor, cta in (('en/index.html', '<main class="wrap">', cta_en),
                       ('shop/index.html', '<main>', cta_ar.replace('/go/sub/', '/go/sub/shop/'))):
    s = open(f, encoding='utf-8').read()
    if 'sub-cta' in s:
        print('already there:', f)
        continue
    if anchor not in s:
        print('anchor missing:', f)
        continue
    s = s.replace(anchor, anchor + cta, 1)
    open(f, 'w', encoding='utf-8').write(s)
    print('cta added:', f, 'len', len(s))
