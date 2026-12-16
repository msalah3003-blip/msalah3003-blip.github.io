import json,hashlib,os,subprocess,zipfile
def sha(f): return hashlib.sha256(open(f,'rb').read()).hexdigest()
D=json.load(open('out/fire_design.json'))
t=D['totals']
sheets=[('F-001','غلاف الحزمة وأساس التصميم','المصادر بتواريخ القراءة · البنود · حدود الحزمة'),
        ('F-101','توزيع الكواشف ونقاط النداء','المسقط بالكامل · 9 كواشف · مقياس رسم'),
        ('F-104','جدول الفراغات وفحص التغطية','14 فراغ · أبعد نقطة 3.99 م'),
        ('F-102','مخطط أحادي الخط وحساب البطارية','منطقة واحدة · 2.2 A·h · فحص مستوى الصوت'),
        ('F-103','مكافحة الحريق اليدوية','طفايتان · أقصى مسار 14.3 م')]
pk=json.load(open('package.json'))
pk['computed_at']=D['computed_at']; pk['design_sha']=sha('out/fire_design.json')[:12]; pk['totals']=t
pk['sheets']=[dict(code=c,title_ar=ti,note=n,file=f'out/{c}.pdf',sha256=sha(f'out/{c}.pdf'),bytes=os.path.getsize(f'out/{c}.pdf')) for c,ti,n in sheets]
pk['package_pdf']='out/F-PACKAGE_FIRE_2026-12-16.pdf'
json.dump(pk,open('package.json','w'),ensure_ascii=False,indent=1)
subprocess.run(['pdfunite']+[f'out/{c}.pdf' for c,_,_ in sheets]+['out/F-PACKAGE_FIRE_2026-12-16.pdf'],check=True)
files=['fire.json','fire_engine.py','gen_fire.py','gen_cover_fire.py','gen_page_fire.py','build_package.py','package.json','index.html']+[f'out/{c}.pdf' for c,_,_ in sheets]+['out/F-PACKAGE_FIRE_2026-12-16.pdf','out/fire_design.json']
with open('MANIFEST.txt','w') as m:
    m.write('F-PACKAGE — قسم الحريق (F) · demo-apt-150 · '+D['computed_at']+'\n')
    for f in files: m.write(f'{sha(f)}  {os.path.getsize(f):>8}  {f}\n')
with zipfile.ZipFile('F-PACKAGE_FIRE_2026-12-16.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files: z.write(f)
print('package:',os.path.getsize('out/F-PACKAGE_FIRE_2026-12-16.pdf'),'zip:',os.path.getsize('F-PACKAGE_FIRE_2026-12-16.zip'))
