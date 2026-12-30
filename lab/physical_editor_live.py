"""Disposable guest: actual VS Code, saved-file oracle, no simulated editor."""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import argparse
import ctypes as c
from ctypes import wintypes as w
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import physical

def main():
    if os.environ.get('TERPPILOT_DISPOSABLE_INPUT')!='yes':raise SystemExit('Only on a disposable Windows guest')
    parser=argparse.ArgumentParser()
    parser.add_argument('--exe',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--runs',type=int,default=30)
    parser.add_argument('--lengths',type=int,nargs='+',default=[20,300,5000])
    args=parser.parse_args()
    import page
    home=args.output.parent
    target=home/('terppilot-input-'+uuid.uuid4().hex[:8]+'.txt')
    target.write_text('',encoding='utf-8')
    profile=home/(target.stem+'-profile')
    (profile/'User').mkdir(parents=True,exist_ok=True)
    (profile/'User/settings.json').write_text(json.dumps({'editor.accessibilitySupport':'on','workbench.startupEditor':'none','editor.autoIndent':'full','files.autoSave':'off'}),encoding='utf-8')
    p=subprocess.Popen([str(args.exe),'--force-renderer-accessibility','--disable-extensions','--user-data-dir',str(profile),'--new-window',str(target)],cwd=home,shell=False)
    u=c.WinDLL('user32')
    enum=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    u.EnumWindows.argtypes=[enum,w.LPARAM]
    u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
    u.SetForegroundWindow.argtypes=[w.HWND]
    u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    found=[]
    def visit(h,unused):
        title=c.create_unicode_buffer(512)
        u.GetWindowTextW(h,title,len(title))
        if target.name in title.value:found.append(h)
        return True
    end=time.monotonic()+30
    while not found and time.monotonic()<end:
        u.EnumWindows(enum(visit),0)
        time.sleep(.05)
    if not found:raise RuntimeError('editor window did not appear')
    hwnd=found[0]
    u.SetForegroundWindow(hwnd)
    root=page.client().ElementFromHandle(hwnd)
    skip=None
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        skip=root.FindFirst(4,page.client().CreatePropertyCondition(30005,'Continue without Signing In'))
        if skip:break
        time.sleep(.05)
    if skip:
        skip.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke()
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            finish=root.FindFirst(4,page.client().CreatePropertyCondition(30005,'Get Started'))
            if finish:
                finish.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke()
                break
            time.sleep(.05)
        time.sleep(.2)
    rows=[]
    try:
        for length in args.lengths:
            seed='word\t\U0001f642\u03a9\n  next\n'
            text=(seed*(length//len(seed)+1))[:length]
            for n in range(args.runs):
                initial=None
                try:
                    with physical.Session(hwnd) as hand:
                        hand.chord([17,49])
                        hand.pause(.05)
                        hand.chord([17,65])
                        hand.chord([8])
                        ready=time.monotonic()+2
                        while time.monotonic()<ready:
                            cleared=hand.backend.text_state()
                            if cleared.text == "" or cleared.text is None and cleared.caret == (0,0):
                                break
                            hand.pause(.02)
                        initial=asdict(hand.backend.text_state())
                        focused=page.client().GetFocusedElement()
                        initial['uia']={'name':focused.CurrentName,'type':focused.CurrentControlType,'class':focused.CurrentClassName}
                        began=time.perf_counter()
                        result=hand.text(text)
                        elapsed=time.perf_counter()-began
                        hand.chord([17,83])
                        deadline=time.monotonic()+2
                        while time.monotonic()<deadline and physical.tidy(target.read_text('utf-8-sig'))!=text:hand.pause(.01)
                        got=physical.tidy(target.read_text('utf-8-sig'))
                    row=dict(app='VS Code',length=length,run=n,right=got==text,wrong=sum(a!=b for a,b in zip(text,got)),lost=max(0,len(text)-len(got)),seconds=elapsed,method=result.method,verified=result.verified)
                except Exception as exc:
                    buttons=page.client().ElementFromHandle(hwnd).FindAll(4,page.client().CreatePropertyCondition(30003,50000))
                    row=dict(app='VS Code',length=length,run=n,right=False,error=str(exc),initial=initial,state=asdict(hand.backend.text_state()),
                             buttons=[buttons.GetElement(k).CurrentName for k in range(buttons.Length)])
                rows.append(row)
                print(json.dumps(row),flush=True)
                args.output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
                if not row['right']:break
    finally:
        u.PostMessageW(hwnd,0x10,0,0)
        if p.poll() is None:
            try:p.wait(5)
            except subprocess.TimeoutExpired:p.terminate()
    return int(any(not row['right'] for row in rows))

if __name__=='__main__':sys.exit(main())
