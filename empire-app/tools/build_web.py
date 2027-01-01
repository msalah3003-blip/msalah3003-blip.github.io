#!/usr/bin/env python3
"""Publish the app as a page that opens in a browser.

The app is one HTML file that talks to the phone through a bridge (`window.Android`). On Pages there
is no bridge, so this build adds a small web bridge underneath the same names: reads go out with
fetch, links open in a tab, and anything that needs the phone (vault, notifications, APK install,
biometrics) stays absent so the app's own try/catch paths report it as unavailable instead of
pretending it works.

Nothing else in the app is rewritten: the file served is the same file the APK carries, byte for byte,
plus that bridge. If the two ever diverge the browser copy is the one that lies, so they are built
from one source every time.

Usage: build_web.py [--src android/app/src/main/assets/index.html] [--out empire-app/index.html]
"""

import argparse
import pathlib
import shutil
import sys

BRIDGE = r"""
<script>
/* Web bridge: the app is the same file the APK carries. On a phone the native layer provides these;
   here fetch does the reading and the browser does the opening. Anything that genuinely needs the
   device is left undefined on purpose, so the app says "not available" instead of faking it. */
(function(){
  if(window.Android) return;
  var A={};
  A.pub=function(id,url){
    fetch(String(url),{cache:'no-store'}).then(function(r){
      return r.text().then(function(t){ try{window.__r(id,r.status,t);}catch(e){} });
    }).catch(function(){ try{window.__r(id,0,'');}catch(e){} });
  };
  A.req=function(id,method,path,body){
    fetch(String(path),{method:String(method||'GET'),headers:{'Content-Type':'application/json'},body:body||undefined})
      .then(function(r){ return r.text().then(function(t){ try{window.__r(id,r.status,t);}catch(e){} }); })
      .catch(function(){ try{window.__r(id,0,'');}catch(e){} });
  };
  A.open=function(u){try{window.open(String(u),'_blank','noopener');return true;}catch(e){return false;}};
  A.openTab=A.open;
  A.openSite=A.open;
  A.openExt=A.open;
  A.openVault=function(){return false;};
  A.copy=function(t){try{navigator.clipboard.writeText(String(t||''));}catch(e){}};
  A.saveText=function(n,t){try{var b=new Blob([String(t||'')],{type:'text/plain'});var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=String(n||'file.txt');a.click();}catch(e){}};
  A.download=A.open;
  A.base=function(){return '';};
  A.appVer=function(){return '?';};
  A.appCode=function(){return 0;};
  A.notifOk=function(){return false;};
  A.lockState=function(){return 'off';};
  window.Android=A;
})();
</script>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='android/app/src/main/assets/index.html')
    ap.add_argument('--out', default='empire-app/index.html')
    a = ap.parse_args()
    src = pathlib.Path(a.src)
    html = src.read_text(encoding='utf-8')
    if 'Web bridge' in html:
        sys.exit('refusing: the source already carries a web bridge')
    i = html.find('<head>')
    if i < 0:
        sys.exit('refusing: no <head> in the source')
    out_html = html[:i + len('<head>')] + BRIDGE + html[i + len('<head>'):]
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(out_html, encoding='utf-8')
    print('wrote %s · %d bytes (source %d + bridge %d)' % (out, len(out_html.encode()), len(html.encode()), len(BRIDGE.encode())))

    # Pictures the app shows from its own folder; without them the page renders with broken images.
    assets = src.parent
    for name in ('brand.png',):
        s = assets / name
        if s.exists():
            shutil.copy2(s, out.parent / name)
            print('  copied', name)
    icons = assets / 'icons'
    if icons.is_dir():
        dst = out.parent / 'icons'
        dst.mkdir(exist_ok=True)
        for p in icons.iterdir():
            if p.is_file():
                shutil.copy2(p, dst / p.name)
        print('  copied icons/', len(list(icons.iterdir())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
