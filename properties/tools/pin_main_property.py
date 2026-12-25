import re,sys
P='properties/index.html';M='ala-ras-kol-daqiqa';T='25 ديسمبر 2026'
N=[('fb-groups','بوستات جروبات فيسبوك','بوستات جاهزة للنسخ لجروبات فيسبوك: ١٢ بوست، أربع جروبات، وتحديث أسبوعي.'),
('fiqh-bebasata','فقه ببساطة','أسئلة فقهية حقيقية، كل واحدة بأقوال المذاهب وأدلتها من كتبهم، من غير ترجيح ومن غير فتوى.'),
('qasas-al-anbiya','قصص الأنبياء بالدليل','قصص الأنبياء كما جاءت في القرآن والحديث الصحيح: كل حديث بكتابه ورقمه، وكل آية بسورتها، بلا إسرائيليات وبلا فتوى.')]
s=open(P,encoding='utf-8').read()
if re.search(r'<h2>مواقع <span class="count">\d+</span></h2>\s*<div class="pgrid">\s*<article class="pcard"><h3><a href="[^"]*'+M,s) and all(x[0] in s for x in N):
    print('already done');sys.exit(0)
i=s.index(M);a=s.rindex('<article class="pcard">',0,i);b=s.index('</article>',i)+10
pin=s[a:b];s=s[:a]+s[b:]
pin=pin.replace('</h3>','</h3><p class="meta" style="margin:.1em 0 .3em"><b>الموقع الرئيسي</b></p>',1)
def sec(t):
    return re.search(r'<h2>'+t+r' <span class="count">(\d+)</span></h2>',s).start()
g=s.index('<div class="pgrid">',sec('مواقع'))+len('<div class="pgrid">')
s=s[:g]+pin+s[g:]
have=set(re.findall(r'href="https://msalah3003-blip\.github\.io/([^/"]+)/"',s))
C='<article class="pcard"><h3><a href="https://msalah3003-blip.github.io/%s/"><bdi dir="ltr">%s</bdi></a></h3><p class="subj"><bdi dir="rtl">%s</bdi></p><p class="meta">العربية</p><p class="none">لا موضوع مطابق في آخر قراءة.</p></article>'
add=[C%x for x in N if x[0] not in have]
c=s.rindex('</div>',0,sec('مدونات'));s=s[:c]+''.join(add)+s[c:]
print('added %d sites, main property first'%len(add))
H=['مواقع','مدونات','قنوات فيديو'];bnds=[sec(t) for t in H]+[s.index('</main>')]
cnt=[len(re.findall(r'<article class="pcard">',s[bnds[k]:bnds[k+1]])) for k in range(3)]
for k,t in enumerate(H):
    s=re.sub(r'<h2>'+t+r' <span class="count">\d+</span></h2>','<h2>%s <span class="count">%d</span></h2>'%(t,cnt[k]),s,1)
om=re.search(r'<p class="meta">مواقع: <b>\d+</b>.*?</p>',s,re.S).group(0)
gn=re.search(r'آخر توليد: <bdi dir="ltr">([^<]*)</bdi>',om)
nm='<p class="meta">مواقع: <b>%d</b> · مدونات: <b>%d</b> · قنوات فيديو: <b>%d</b> · إجمالي الفهرس: <b>%d</b> · آخر توليد للملف: <bdi dir="ltr">%s</bdi> · آخر تحديث للصفحة: %s</p>'%(cnt[0],cnt[1],cnt[2],sum(cnt),gn.group(1) if gn else '',T)
s=s.replace(om,nm,1)
open(P,'w',encoding='utf-8').write(s)
print('counts',cnt,sum(cnt),len(s))

# نفس القاعدة في المولّد، لو الفيد رجّع بلوك properties تاني
g='properties/tools/build_properties.py'
t=open(g,encoding='utf-8').read()
if 'MAIN_PROPERTY' in t:
    print('generator: already carries the rule')
else:
    t=t.replace("def kind(r):","MAIN_PROPERTY = 'ala-ras-kol-daqiqa'  # الموقع الرئيسي: قسم المواقع وأول كارت فيه\n\ndef kind(r):",1)
    t=t.replace("    if 'blogspot.com' in u:","    if r.get('slug') == MAIN_PROPERTY:\n        return 'sites'\n    if 'blogspot.com' in u:",1)
    t=t.replace("    rs = sorted(groups[key], key=lambda r: -(r.get('topic_count') or 0))","    rs = sorted(groups[key], key=lambda r: (0 if r.get('slug') == MAIN_PROPERTY else 1, -(r.get('topic_count') or 0)))",1)
    open(g,'w',encoding='utf-8').write(t)
    print('generator: main property pinned first in the sites section')
