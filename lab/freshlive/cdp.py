import json, threading, time, urllib.request
import websocket
class Tab:
    """One Chrome tab, asked from any thread."""
    def __init__(self, port=9333, title=None):
        end = time.time() + 20
        while True:
            try:
                tabs = [t for t in json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json')) if t['type'] == 'page' and (not title or title in t['title'])]
                if tabs: break
            except OSError: pass
            if time.time() > end: raise SystemExit('no tab')
            time.sleep(.2)
        self.ws, self.n, self.lock = websocket.create_connection(tabs[0]['webSocketDebuggerUrl'], suppress_origin=True, max_size=None) if False else websocket.create_connection(tabs[0]['webSocketDebuggerUrl'], suppress_origin=True), 0, threading.Lock()
    def call(self, method, **params):
        with self.lock:
            self.n += 1; self.ws.send(json.dumps(dict(id=self.n, method=method, params=params)))
            while True:
                r = json.loads(self.ws.recv())
                if r.get('id') == self.n:
                    if 'error' in r: raise RuntimeError(r['error'])
                    return r['result']
    def js(self, code):
        r = self.call('Runtime.evaluate', expression=code, returnByValue=True, awaitPromise=True)
        if 'exceptionDetails' in r: raise RuntimeError(json.dumps(r['exceptionDetails'])[:400])
        return r['result'].get('value')
    def go(self, url):
        self.call('Page.navigate', url=url); time.sleep(.15)
        for _ in range(100):
            try:
                if self.js('document.readyState') == 'complete': return
            except RuntimeError: pass
            time.sleep(.05)
