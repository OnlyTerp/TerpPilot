"""Disposable guest: Chromium textarea with actual autocomplete and auto-indent."""
import argparse
import ctypes as c
from dataclasses import asdict
from ctypes import wintypes as w
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import physical

HTML = '''<!doctype html><title>TerpPilot input acceptance</title>
<textarea id="edit" style="width:900px;height:600px;font:16px monospace" spellcheck="false"></textarea>
<script>
const edit=document.querySelector('textarea');
edit.addEventListener('input', e=>{
  const a=edit.selectionStart,b=edit.selectionEnd,v=edit.value;
  if(e.inputType==='insertText' && e.data==='w') {
    edit.value=v.slice(0,a)+'orld'+v.slice(b);
    edit.setSelectionRange(a,a+4);
  } else if((e.inputType==='insertLineBreak' || e.data==='\\n' || e.data==='\\r') && a===b) {
    edit.value=v.slice(0,a)+'  '+v.slice(b);
    edit.setSelectionRange(a+2,a+2);
  }
});
</script>'''


def main():
    if os.environ.get("TERPPILOT_DISPOSABLE_INPUT") != "yes":
        raise SystemExit("Only on a disposable Windows guest")
    parser=argparse.ArgumentParser()
    parser.add_argument('--runs',type=int,default=30)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    from playwright.sync_api import sync_playwright
    u=c.WinDLL('user32')
    enum=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    u.EnumWindows.argtypes=[enum,w.LPARAM]
    u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
    u.SetForegroundWindow.argtypes=[w.HWND]
    rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=False,args=['--force-renderer-accessibility','--window-position=80,80','--window-size=1100,850'])
        try:
            page=browser.new_page(viewport={'width':1000,'height':700})
            page.set_content(HTML)
            found=[]
            def visit(h,data):
                name=c.create_unicode_buffer(512)
                u.GetWindowTextW(h,name,len(name))
                if 'TerpPilot input acceptance' in name.value:found.append(h)
                return True
            deadline=time.monotonic()+5
            while not found and time.monotonic()<deadline:
                u.EnumWindows(enum(visit),0)
                page.wait_for_timeout(50)
            if not found:raise RuntimeError('browser window unavailable')
            hwnd=found[0]
            u.SetForegroundWindow(hwnd)
            page.locator('#edit').focus()
            time.sleep(.2)
            for length in (20,300,5000):
                seed='word\t\U0001f642\u03a9\n  next\n'
                text=(seed*(length//len(seed)+1))[:length]
                for n in range(args.runs):
                    page.locator('#edit').fill('')
                    page.locator('#edit').focus()
                    began=time.perf_counter()
                    try:
                        with physical.Session(hwnd) as hand:
                            initial=asdict(hand.backend.text_state())
                            result=hand.text(text)
                        got=page.locator('#edit').input_value()
                        row=dict(app='Chromium autocomplete textarea',length=length,run=n,right=got==text,
                                 wrong=sum(a!=b for a,b in zip(text,got)),lost=max(0,len(text)-len(got)),
                                 seconds=time.perf_counter()-began,delivered=result.delivered,verified=result.verified)
                    except Exception as exc:
                        got=page.locator('#edit').input_value()
                        row=dict(app='Chromium autocomplete textarea',length=length,run=n,right=False,error=str(exc),
                                 wrong=sum(a!=b for a,b in zip(text,got)),lost=max(0,len(text)-len(got)),
                                 seconds=time.perf_counter()-began,value=got,initial=initial,state=asdict(hand.backend.text_state()))
                    rows.append(row)
                    print(json.dumps(row),flush=True)
                    args.output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
                    if not row['right']:break
            for length in (20,300,5000):
                samples=[r for r in rows if r['length']==length]
                times=sorted(r['seconds'] for r in samples)
                print(json.dumps(dict(length=length,runs=len(samples),right=sum(r['right'] for r in samples),median=statistics.median(times),p95=times[math.ceil(.95*len(times))-1])),flush=True)
        finally:browser.close()
    return int(any(not r['right'] for r in rows))


if __name__=='__main__':sys.exit(main())
