"""Disposable guest: Stop during real Unicode batches, measured to return/release."""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import physical

def main():
    if os.environ.get('TERPPILOT_DISPOSABLE_INPUT')!='yes':raise SystemExit('Only on a disposable Windows guest')
    parser=argparse.ArgumentParser()
    parser.add_argument('--runs',type=int,default=200)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    u=c.WinDLL('user32')
    enum=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    u.EnumWindows.argtypes=[enum,w.LPARAM]
    u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
    u.SetForegroundWindow.argtypes=u.IsWindowVisible.argtypes=[w.HWND]
    u.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    p=subprocess.Popen(['notepad.exe'],cwd=args.output.parent,shell=False)
    found=[]
    def visit(h,data):
        pid=w.DWORD()
        u.GetWindowThreadProcessId(h,c.byref(pid))
        if pid.value==p.pid and u.IsWindowVisible(h):found.append(h)
        return True
    deadline=time.monotonic()+10
    while not found and time.monotonic()<deadline:
        u.EnumWindows(enum(visit),0)
        time.sleep(.05)
    if not found:raise RuntimeError('Notepad unavailable')
    hwnd=found[0]
    u.SetForegroundWindow(hwnd)
    time.sleep(.2)
    rng=random.Random(522)
    text=('ab\U0001f642\u03a9'*2500)
    rows=[]
    try:
        for run in range(args.runs):
            signal={}
            with physical.Session(hwnd) as hand:
                blank=c.create_unicode_buffer('')
                u.SendMessageW(hand.backend.gui().focus,0xC,0,c.addressof(blank))
                route=('session_stop','global_stop','user_input')[run%3]
                def stop():
                    signal['at']=time.perf_counter()
                    if route=='session_stop':
                        hand.stop('random acceptance stop')
                    elif route=='global_stop':
                        physical.stop_all()
                    else:
                        packet=physical.packet((0,1,0,0,1),0)
                        hand.backend.u.SendInput(1,c.byref(packet),c.sizeof(physical.Input))
                timer=threading.Timer(rng.uniform(.001,.02),stop)
                timer.start()
                try:
                    hand.text(text,method='keys')
                    error='not interrupted'
                except physical.DeliveryError as exc:
                    error=str(exc)
                returned=time.perf_counter()
                timer.join()
            released=time.perf_counter()
            got=hand.backend.text_state().text
            stuck=[key for key in (1,2,4,16,17,18,231) if u.GetAsyncKeyState(key)&0x8000]
            changed=released
            # Hook receipt precedes the app's processing of already-queued
            # WM_CHAR messages. Observe through the requested 100ms boundary,
            # rather than mistaking a transient UTF-16 read for final text.
            while time.perf_counter()<signal['at']+.1:
                now=hand.backend.text_state().text
                if now!=got:
                    got,changed=now,time.perf_counter()
                time.sleep(.002)
            time.sleep(.02)
            stable=hand.backend.text_state().text==got
            row=dict(run=run,route=route,stop_to_return_ms=1000*(returned-signal['at']),stop_to_release_ms=1000*(released-signal['at']),
                     last_change_ms=1000*(changed-signal['at']),characters=len(got),prefix=text.startswith(got),stable=stable,
                     accounted=len(got)==hand.progress.delivered,stuck=stuck,progress=vars(hand.progress),error=error)
            rows.append(row)
            args.output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
        times=sorted(r['stop_to_release_ms'] for r in rows)
        summary=dict(runs=len(rows),median_ms=statistics.median(times),p95_ms=times[math.ceil(.95*len(times))-1],max_ms=max(times),stuck=sum(bool(r['stuck']) for r in rows),wrong_prefix=sum(not r['prefix'] for r in rows),continued=sum(not r['stable'] for r in rows),over_100ms=sum(r['stop_to_release_ms']>100 for r in rows))
        summary.update(unaccounted=sum(not r['accounted'] for r in rows),max_last_change_ms=max(r['last_change_ms'] for r in rows),
                       nonempty=sum(bool(r['characters']) for r in rows))
        print(json.dumps(summary),flush=True)
        return int(any(r['stuck'] or not r['prefix'] or not r['stable'] or not r['accounted'] or r['last_change_ms']>100 or r['stop_to_release_ms']>100 or r['stop_to_return_ms']<0 for r in rows) or not any(r['characters'] for r in rows))
    finally:
        p.terminate()
        p.wait(5)

if __name__=='__main__':sys.exit(main())
