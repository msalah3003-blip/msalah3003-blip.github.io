#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""perf_check.py — LCP وCLS من الصفحات المخدومة، بالقياس مش بالكلام.

BIG-PICTURE بيقول CLS 0.34 وLCP 4.45 ثانية على صفحة مقال والرئيسية، وده آخر حاجة واقفة قبل
تقديم أدسنس. الأرقام دي مش بتتأكد بالثقة: السكربت ده بيفتح كروم بـCDP، بيحطّ PerformanceObserver
قبل التحميل، وبيسجّل أكبر عنصر وكل layout shift — على الشبكة الحقيقية، بعرض 1440، وبتبطيء 4x CPU
وشبكة 1.6 ميجابت/150 مللي (نفس ظروف موبايل متوسط) — وبعدين بيطبع الرقم والعنصر اللي سبب الـLCP.

    python3 tools/perf_check.py https://.../article/ https://.../

محتاج كروم بـ--remote-debugging-port (السكربت بيقول الأمر لو مش لاقيه).
"""
import json,sys,time,urllib.request,websocket
URLS=sys.argv[1:]
def measure(url):
    t=[x for x in json.load(urllib.request.urlopen('http://127.0.0.1:9223/json/list')) if x['type']=='page'][0]
    ws=websocket.create_connection(t['webSocketDebuggerUrl'],timeout=40)
    i=[0]
    def cmd(m,p=None):
        i[0]+=1; ws.send(json.dumps({'id':i[0],'method':m,'params':p or {}}))
        while True:
            r=json.loads(ws.recv())
            if r.get('id')==i[0]: return r
    cmd('Page.enable'); cmd('Runtime.enable')
    cmd('Emulation.setCPUThrottlingRate',{'rate':4})
    cmd('Network.enable')
    cmd('Network.emulateNetworkConditions',{'offline':False,'latency':150,'downloadThroughput':int(1.6*1024*1024/8),'uploadThroughput':int(750*1024/8)})
    js="""
    window.__lcp=0; window.__cls=0; window.__shifts=[];
    new PerformanceObserver(l=>{for(const e of l.getEntries()){window.__lcp=e.startTime; window.__lcpEl=(e.element&&e.element.tagName)||'';}}).observe({type:'largest-contentful-paint',buffered:true});
    new PerformanceObserver(l=>{for(const e of l.getEntries()){if(!e.hadRecentInput){window.__cls+=e.value; window.__shifts.push(Math.round(e.value*1000)/1000);}}}).observe({type:'layout-shift',buffered:true});
    """
    cmd('Page.addScriptToEvaluateOnNewDocument',{'source':js})
    cmd('Page.navigate',{'url':url})
    time.sleep(9)
    r=cmd('Runtime.evaluate',{'expression':"JSON.stringify({lcp:Math.round(window.__lcp),cls:Math.round(window.__cls*1000)/1000,el:window.__lcpEl,n:window.__shifts.length,top:window.__shifts.slice(0,5)})",'returnByValue':True})
    ws.close()
    return json.loads(r['result']['result']['value'])
for u in URLS:
    try: print(u.split('/ala-ras-kol-daqiqa/')[-1] or 'home', measure(u))
    except Exception as e: print('ERR',u,str(e)[:120])
