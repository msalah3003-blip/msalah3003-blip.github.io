import json,hashlib,os,zipfile,datetime
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
D=json.load(open('out/interior_design.json')); t=D['totals']
sheets=[('I-001','غلاف الحزمة وأساس التصميم والمصادر'),('I-101','فحص الفراغات على الكود المصري'),
        ('I-102','جدول التشطيبات والمساحات'),('I-103','كميات التشطيبات بالهالك')]
pk=dict(schema='empire.package/1',id='I-PACKAGE-2026-12-16',title_ar='حزمة التخصص الداخلي (I)',
        generated_at=datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
        status='design-stage — مش للتنفيذ',
        totals=t,sheets=[dict(code=c,title_ar=ti,file=f'out/{c}.pdf',sha256=sha(f'out/{c}.pdf'),bytes=os.path.getsize(f'out/{c}.pdf')) for c,ti in sheets],
        package_pdf='out/I-PACKAGE_INTERIOR_2026-12-16.pdf',
        claims=['كل مساحة ومحيط محسوب من مستطيلات الشقة نفسها اللي الكهرباء والصحي والحريق اتبنوا عليها',
                'فحص الفراغات على المواد 93 و94 و96 و97 من لائحة قانون البناء 119/2008 — النصوص مقروءة بتاريخ 16 ديسمبر 2026',
                'الكميات صافية من الهندسة + هالك ممارسة معلن — مفيش تسعير ومفيش خصم فتحات'])
json.dump(pk,open('package.json','w'),ensure_ascii=False,indent=1)
files=['interior.json','interior_engine.py','gen_interior.py','build_package.py','build.sh','package.json']+[f'out/{c}.pdf' for c,_ in sheets]+['out/I-PACKAGE_INTERIOR_2026-12-16.pdf','out/interior_design.json']
with open('MANIFEST.txt','w') as m:
    m.write('I-PACKAGE — قسم الداخلي · demo-apt-150 · '+pk['generated_at']+'\n')
    for f in files: m.write(f'{sha(f)}  {os.path.getsize(f):>8}  {f}\n')
with zipfile.ZipFile('I-PACKAGE_INTERIOR_2026-12-16.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files: z.write(f)
print('package',os.path.getsize('out/I-PACKAGE_INTERIOR_2026-12-16.pdf'),'zip',os.path.getsize('I-PACKAGE_INTERIOR_2026-12-16.zip'))
