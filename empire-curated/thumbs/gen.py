import subprocess, html, os
E=[("01","متجادلش في العدد","الكهف · آية ٢٥","٣٠٩"),
("02","تلات آيات","سورة الكوثر","١٠٨"),
("03","أعظم آية","البقرة · آية ٢٥٥","٢٥٥"),
("04","سنة الفيل","مكة · ٥٧٠ م","٥٧٠"),
("05","رحلة الشتا والصيف","سورة قريش","١٠٦"),
("06","مش سايبك","سورة الضحى","٩٣"),
("07","ليلة = ٨٣ سنة","سورة القدر","٩٧"),
("08","حفرة نار","سورة البروج","٨٥"),
("09","ولا يستثنون","سورة القلم","٦٨"),
("10","ألا تحزني","مريم · آية ٢٣","١٩"),
("11","أحطت بما لم تحط به","النمل · آية ٢٢","٢٧"),
("12","نملة","النمل · آية ١٨","٢٧"),
("13","١١ كوكب","يوسف · آية ٤","١٢"),
("14","نهر واحد","البقرة · آية ٢٤٩","٢٤٩")]
TPL = """<!doctype html><html dir="rtl"><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;width:1280px;height:720px;overflow:hidden}}
body{{background:#0B1B33;font-family:'Noto Sans Arabic','DejaVu Sans',sans-serif;position:relative}}
.pat{{position:absolute;inset:0;opacity:.10;
background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='110' height='110'><g fill='none' stroke='%23D4AF37' stroke-width='1.4'><rect x='18' y='18' width='74' height='74'/><rect x='18' y='18' width='74' height='74' transform='rotate(45 55 55)'/></g></svg>");
background-size:110px 110px}}
.frame{{position:absolute;inset:16px;border:3px solid rgba(212,175,55,.55)}}
.num{{position:absolute;top:34px;left:52px;color:#D4AF37;font-size:78px;font-weight:900;line-height:1}}
.big{{position:absolute;top:50%;right:0;left:0;transform:translateY(-58%);text-align:center;color:#F5ECD6;
font-weight:900;font-size:{fs}px;line-height:1.15;padding:0 70px}}
.small{{position:absolute;bottom:118px;right:0;left:0;text-align:center;color:#D4AF37;font-size:44px;font-weight:700}}
.mark{{position:absolute;bottom:44px;right:64px;color:rgba(212,175,55,.9);font-size:36px;font-weight:700}}
</style><body><div class="pat"></div><div class="frame"></div>
<div class="num">{num}</div><div class="big">{big}</div><div class="small">{small}</div>
<div class="mark">آية وقصة</div></body></html>"""
os.makedirs('thumbs',exist_ok=True)
for n,big,small,num in E:
    fs = 150 if len(big)<=12 else (120 if len(big)<=18 else 96)
    h = TPL.format(fs=fs,big=html.escape(big),small=html.escape(small),num=html.escape(num))
    open(f'/tmp/stock/t{n}.html','w').write(h)
    r=subprocess.run(['google-chrome','--headless=new','--disable-gpu','--hide-scrollbars',
        '--force-device-scale-factor=1','--window-size=1280,720',
        f'--screenshot=/tmp/stock/thumbs/aya-{n}.png', f'file:///tmp/stock/t{n}.html'],capture_output=True)
print("done", len(E))
