#!/usr/bin/env python3
"""Load gate: an APK is publishable only if its script loads completely.
Opens the given APK (local path or URL), runs the app's own script in headless Chrome
with an Android-bridge stub, and fails on any load-time ReferenceError/TypeError or on
any tab in TABS that has no VIEWS entry (page opens, section missing)."""
import sys, os, io, json, zipfile, shutil, tempfile, threading, socketserver, http.server, subprocess, urllib.request

DATA = ('empire-app/data/construction.json','empire-app/data/channel-stats.json','empire-app/data/numbers-history.json',
        'empire-app/data/construction/sustainability.json','empire-app/data/construction/drawing-templates.json',
        'empire-app/data/construction/materials.json','empire-app/data/construction/render-workflow.json',
        'empire-app/data/design-bases.json','empire-app/data/construction/rating-systems.json')
REPO = '/tmp/pgs'

STUB = '''<script>window.__errs=[];window.__rejs=[];
window.onerror=function(m,src,l){window.__errs.push(String(m)+' @'+l);return true;};
window.addEventListener('unhandledrejection',function(ev){window.__rejs.push(String(ev.reason&&ev.reason.message||ev.reason));});
try{
 window.Android=window.Android||{};
 Android.getCfg=function(){return JSON.stringify({profile:'remote',host:'127.0.0.1',port:0});};
 Android.lockState=function(){return JSON.stringify({on:false,until:0});};
 Android.base=function(){return 'http://127.0.0.1:1';};
 Android.version=function(){return 'gate';};Android.appVer=function(){return 'gate';};
 Android.devState=function(){return JSON.stringify({enrolled:false});};
 Android.vaultLocked=function(){return '1';};Android.vaultHasHost=function(){return 'L';};
 Android.get=function(){return '';};Android.open=function(){};
 Android.pub=function(id,url){var u=String(url).replace(/^https?:\\/\\/[^/]+\\//,'').replace(/\\?.*$/,'');
   fetch('/'+u,{cache:'no-store'}).then(function(r){return r.text().then(function(t){window.__r(id,r.status,t);});}).catch(function(){window.__r(id,0,'{}');});};
 Android.req=function(id,m,p,b){var u=String(p).replace(/^https?:\\/\\/[^/]+\\//,'').replace(/\\?.*$/,'');
   fetch('/'+u,{cache:'no-store'}).then(function(r){return r.text().then(function(t){window.__r(id,r.status,t);});}).catch(function(){window.__r(id,0,'');});};
}catch(e){}
</script>'''

PROBE = '''<script>setTimeout(function(){
 var tabs=null,views=null;
 try{tabs=(typeof TABS!=='undefined'&&TABS)?TABS.map(function(t){return String(t[0]);}):null;}catch(e){}
 try{views=(typeof VIEWS!=='undefined'&&VIEWS)?Object.keys(VIEWS):null;}catch(e){}
 var missing=(tabs&&views)?tabs.filter(function(t){return views.indexOf(t)<0;}):['TABS/VIEWS unreadable'];
 document.title='GATE'+JSON.stringify({errs:window.__errs||[],rejs:window.__rejs||[],tabs:tabs,views:views,missing:missing});
},4200);</script>'''

def main():
    src = sys.argv[1]
    if src.startswith('http'):
        req = urllib.request.Request(src, headers={'User-Agent':'curl/8.0'})
        raw = urllib.request.urlopen(req, timeout=120).read()
    else:
        raw = open(src,'rb').read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        html = z.read('assets/index.html').decode('utf-8')
    out = tempfile.mkdtemp(prefix='loadgate-')
    for rel in DATA:
        s = os.path.join(REPO, rel); d = os.path.join(out, rel)
        if os.path.exists(s):
            os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy(s, d)
    html = html.replace('<head>', '<head>' + STUB, 1).replace('</body>', PROBE + '</body>', 1)
    open(os.path.join(out,'index.html'),'w',encoding='utf-8').write(html)
    os.chdir(out)
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(('127.0.0.1', 0), Q)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = subprocess.run(['google-chrome','--headless=new','--no-sandbox','--disable-gpu','--hide-scrollbars',
                        '--virtual-time-budget=20000','--window-size=430,1200','--dump-dom',
                        'http://127.0.0.1:%d/index.html' % port], capture_output=True, text=True, timeout=180)
    srv.shutdown()
    import re
    m = re.search(r'<title>GATE(\{.*?\})</title>', p.stdout, re.S)
    if not m:
        print('LOAD GATE FAIL: probe never ran (script died before 4.2s or page blank)')
        t = re.search(r'<title>([^<]*)</title>', p.stdout)
        print('title was:', t.group(1)[:200] if t else 'none')
        return 1
    d = json.loads(m.group(1))
    fatal = [e for e in d['errs']]
    fatal_rej = [r for r in d['rejs'] if 'ReferenceError' in r or 'TypeError' in r]
    ok = True
    if fatal:
        ok = False; print('LOAD GATE FAIL: load-time error(s):', fatal)
    if fatal_rej:
        ok = False; print('LOAD GATE FAIL: async ReferenceError/TypeError:', fatal_rej)
    if d['missing']:
        ok = False; print('LOAD GATE FAIL: tabs with no view:', d['missing'])
    print('tabs=%s views=%s' % (d['tabs'], d['views']))
    if d['rejs']:
        print('non-fatal rejections:', d['rejs'][:4])
    print('LOAD GATE:', 'PASS' if ok else 'FAIL', '| source:', src[:110])
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
