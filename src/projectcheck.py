"""Check one locally requested interaction. Never drive the user's signed-in browser."""
import asyncio
import base64
import io
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import effects
import pc
import privacy


@dataclass(frozen=True)
class Result:
    worked: bool | None = False
    fault: str = ''

    def report(self):
        if self.worked:
            return 'the requested action works' + (f' except that {self.fault}.' if self.fault else '.')
        if self.fault and self.worked is False:
            return f'it does not work — {self.fault}.'
        return 'I couldn’t verify the requested action' + (f' — {self.fault}.' if self.fault else '.')


# Only controls named by the user, never an instruction inferred from the page.
RISK = re.compile(r'\b(?:allow|approve|accept|authori[sz]e|confirm|grant|permission|sign|login|log in|account|connect|'
                  r'install|download|upload|publish|deploy|release|push|merge|commit|share|post|submit|send|invite|'
                  r'delete|remove|erase|wipe|discard|pay|buy|purchase|order|checkout|subscribe|transfer|donate)\w*\b')
KEY = re.compile(r'\b(?:press(?:ing)?|tap(?:ping)?|hit(?:ting)?|using) (?:the )?(space(?: ?bar)?|(?:left|right|up|down) arrow|arrow (?:left|right|up|down))\b')


def flat(text):
    return ' '.join(re.findall(r'\w+', text.casefold()))


def contains(text, part):
    return bool(part) and ' ' + part + ' ' in ' ' + text + ' '


def choose(wish, buttons):
    words = flat(wish)
    if RISK.search(words) or privacy.secret(wish):
        return None
    if key := KEY.search(words):
        return 'Space' if key[1].startswith('space') else 'Arrow' + key[1].replace('arrow', '').strip().title()
    found = []
    for button in buttons:
        label = flat(button['label'])
        if (len(label) >= 2 and contains(words, label) and not RISK.search(label)
                and not effects.effect(label) and not effects.sends(label)
                and not effects.means(button.get('id'), button.get('name'))):
            found.append(button)
    return found[0] if len(found) == 1 else None


def outcome(wish, action, before, after, fault):
    """An HTTP 200, a screenshot difference, and an agent's answer are not a postcondition."""
    if not action or not after:
        return Result(None, fault)
    old, words = {flat(line) for line in before['visible']}, flat(wish)
    lines = [flat(line) for line in after['visible']]
    expected = [flat(s) for s in re.findall(r'''(?<!\w)["“‘']([^"”’'\n]{1,80})["”’'](?!\w)''', wish)
                if flat(s) and flat(s) not in old]
    changed = before['pixels'] != after['pixels'] and not after['blank']
    if len(expected) == 1:
        if changed and expected[0] in lines:
            return Result(True, fault)
        if not fault and re.search(r'\b(?:show|say|read|display|print|appear|see)\w*\b', words):
            fault = 'the requested text did not appear after the input'
    else:
        # A newly visible status line from his request, not just any movement or changed text.
        for value in lines:
            if not changed or value in old or not contains(words, value):
                continue
            if len(value) >= 3 or re.search(rf'\b(?:show|spell|say|read|display)s? {re.escape(value)}\b', words):
                return Result(True, fault)
        if re.search(r'\b(?:increment|increase|add one|count up|decrement|decrease|subtract one|count down)\b', words):
            a, b = (re.findall(r'(?<!\w)-?\d+\b', ' '.join(frame['visible'])) for frame in (before, after))
            if len(a) == len(b) == 1 and max(len(a[0]), len(b[0])) < 12:
                delta = -1 if re.search(r'\b(?:decrement|decrease|subtract one|count down)\b', words) else 1
                if changed and int(b[0]) == int(a[0]) + delta:
                    return Result(True, fault)
    if (not changed and not fault and set(lines) == old
            and not re.search(r'\b(?:audio|playback|music|sound|speak|read aloud|silent|copy|clipboard|background|wait|delay|timer|seconds?|does nothing|no effect)\b', words)
            and re.search(r'\b(?:press|click|tap|hit|select|choose|show|say|read|display|print|appear|see|increment|decrement|change|score|status|message|text|visible|become|turn|count|move|jump|reveal)\w*\b', words)):
        fault = 'there was no visible response to the requested input within 1.5 seconds'
    return Result(fault=fault)


# Evaluated in a separate world. A button must be visible, unobstructed, and not a form or link.
VIEW = r'''(() => {
  const buttons = [];
  for (const b of document.querySelectorAll('button,[role="button"]')) {
    if (b.form || b.closest('a,form,[contenteditable]') || b.matches(':disabled,[aria-disabled="true"]')) continue;
    const r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (!b.contains(document.elementFromPoint(x,y)) || !b.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
    const label = (b.innerText || '').trim();
    if (label && label.length <= 80 && (!b.ariaLabel || b.ariaLabel === label))
      buttons.push({label,x,y,id:b.id.slice(0,100),name:(b.name || '').slice(0,100)});
    if (buttons.length >= 60) break;
  }
  // innerText also includes off-screen and transparent output. Check the text itself for occlusion.
  const visible = [], nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let i = 0; i < 400 && nodes.nextNode(); i++) {
    const text = nodes.currentNode, el = text.parentElement, value = text.data.trim();
    if (!value || value.length > 300 || !el.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
    if (/rgba\(.*,\s*0\)$/.test(getComputedStyle(el).color)) continue;
    range.selectNodeContents(text);
    const r = range.getBoundingClientRect();
    if (r.width && r.height && document.elementFromPoint(r.x+r.width/2,r.y+r.height/2) === el) visible.push(value);
  }
  return {url:location.href, text:(document.body?.innerText || '').slice(0,12000), buttons, visible,
          editing:!!document.activeElement?.closest('input,textarea,select,[contenteditable],button,[role="button"],a,form,iframe')};
})()'''


class Tab:
    """One disposable tab. Keep only fixed facts and numbers, never raw log text or URLs."""
    def __init__(self, socket, url, stopped):
        self.socket, self.url, self.stopped = socket, url, stopped
        self.loaded = self.blocked = False
        self.fault, self.request_ids = '', set()

    def event(self, method, p):
        if method == 'Page.loadEventFired':
            self.loaded = True
        elif method == 'Runtime.exceptionThrown':
            details = p['exceptionDetails']
            name = details.get('exception', {}).get('className')
            if name not in ('TypeError', 'SyntaxError', 'ReferenceError', 'RangeError'):
                name = 'JavaScript error'
            self.fault = f'the page threw a {name} on line {int(details["lineNumber"]) + 1}'
        elif method == 'Runtime.consoleAPICalled' and p['type'] == 'error' and not self.fault:
            frames = p.get('stackTrace', {}).get('callFrames', [])
            line = f' on line {int(frames[0]["lineNumber"]) + 1}' if frames else ''
            self.fault = 'the browser console logged an error' + line
        elif method == 'Network.requestWillBeSent':
            url = p['request']['url']
            if url.startswith(self.url) and url.split('?')[0] != self.url + 'favicon.ico':
                self.request_ids.add(p['requestId'])
        elif method == 'Network.responseReceived' and p['requestId'] in self.request_ids:
            status = int(p['response']['status'])
            if status >= 400:
                kind = {'Script': 'script', 'Image': 'image', 'Stylesheet': 'style sheet'}.get(p.get('type'), 'resource')
                self.fault = f'a local {kind} request returned HTTP {status}'
        elif method == 'Network.loadingFailed' and p['requestId'] in self.request_ids and not p.get('canceled') and not self.fault:
            self.fault = 'a local request failed to load'

    def allows(self, request, kind):
        return (request['method'] == 'GET' and request['url'].startswith(self.url)
                and (kind != 'Document' or not self.loaded and request['url'] == self.url))

    def answer(self, event, data):
        """A command that the browser waits for before it answers the last one."""

    async def call(self, method, **params):
        if self.stopped():
            raise pc.Declined('Stopped.')
        await self.socket.send_json(dict(id=1, method=method, params=params))
        while True:
            msg = await self.socket.receive_json()
            if msg.get('id') == 1:
                if 'error' in msg:
                    raise ValueError('Preview check unavailable')
                return msg['result']
            event, data = msg.get('method'), msg.get('params', {})
            if event == 'Fetch.requestPaused':
                allow = not self.stopped() and self.allows(data['request'], data['resourceType'])
                options = dict(requestId=data['requestId'])
                if not allow:
                    self.blocked = True
                    self.request_ids.discard(data.get('networkId'))
                    options['errorReason'] = 'BlockedByClient'
                await self.socket.send_json(dict(id=2, method='Fetch.continueRequest' if allow else 'Fetch.failRequest', params=options))
            elif event:
                self.event(event, data)
                if reply := self.answer(event, data):
                    await self.socket.send_json(dict(id=2, method=reply[0], params=reply[1]))

    async def settle(self, seconds):
        # Pump intercepted requests and console events while asynchronous handlers run.
        await self.call('Runtime.evaluate', expression=f'new Promise(r=>setTimeout(r,{int(seconds * 1000)}))',
                        awaitPromise=True, contextId=self.context)

    async def controls(self):
        got = await self.call('Runtime.evaluate', expression=VIEW, returnByValue=True, contextId=self.context)
        frame = got['result']['value']
        if frame['url'] != self.url or privacy.secret(frame['text']):
            raise ValueError('Preview changed or private')
        return frame

    async def view(self):
        from PIL import Image
        frame = await self.controls()
        shot = await self.call('Page.captureScreenshot', format='png')
        frame['pixels'] = shot['data']
        with Image.open(io.BytesIO(base64.b64decode(shot['data']))) as image:
            frame['blank'] = all(low == high for low, high in image.getextrema())
        return frame

    async def try_one(self, wish):
        for domain in ('Page', 'Runtime', 'Network', 'Fetch'):
            await self.call(domain + '.enable')
        await self.call('Page.setDownloadBehavior', behavior='deny')
        await self.call('Network.setBypassServiceWorker', bypass=True)
        navigation = await self.call('Page.navigate', url=self.url)
        if navigation.get('errorText'):
            return Result()
        while not self.loaded:
            await asyncio.sleep(.04)
            await self.call('Page.getFrameTree')
        world = await self.call('Page.createIsolatedWorld', frameId=navigation['frameId'])
        self.context = world['executionContextId']
        await self.settle(.45)
        before = await self.view()
        if before['blank']:
            await self.settle(1)
            before = await self.view()
        if self.blocked:
            return Result()
        action = choose(wish, before['buttons'])
        if before['blank']:
            return Result(fault=self.fault or 'the page was still blank after loading')
        if not action:
            return outcome(wish, action, before, None, self.fault)
        at_load = self.fault
        if not isinstance(action, str):
            # A hover highlight isn't a response to pressing the button.
            await self.call('Input.dispatchMouseEvent', type='mouseMoved', x=action['x'], y=action['y'])
            await self.settle(.25)
            hovered = await self.view()
            if hovered['text'] != before['text']:
                return Result()
            before = hovered
        current = await self.controls()
        if choose(wish, current['buttons']) != action or current['text'] != before['text'] or self.blocked:
            return Result()
        if isinstance(action, str):
            if current['editing']:
                return Result()
            key = ' ' if action == 'Space' else action
            for event in ('keyDown', 'keyUp'):
                await self.call('Input.dispatchKeyEvent', type=event, code=action, key=key)
        else:
            for event in ('mousePressed', 'mouseReleased'):
                await self.call('Input.dispatchMouseEvent', type=event, button='left', clickCount=1, x=action['x'], y=action['y'])
        await self.settle(.7)
        after = await self.view()
        if not self.fault and before['pixels'] == after['pixels']:
            await self.settle(.8)
            after = await self.view()
        if self.blocked:
            return Result()
        result = outcome(wish, action, before, after, self.fault)
        if result.fault:
            when = 'when I pressed the requested key' if isinstance(action, str) else 'when I pressed the requested button'
            if result.fault == at_load:
                when = 'on opening the page'
            return Result(result.worked, f'{when}, {result.fault}')
        return result


async def debug_port(browser, profile, stopped):
    port_file = profile / 'DevToolsActivePort'
    while not stopped() and browser.alive:
        # On Windows Edge creates this file before releasing its exclusive writer.
        # Wait for both lines within the existing browser startup deadline.
        try:
            lines = port_file.read_text('ascii').splitlines()
        except (FileNotFoundError, PermissionError):
            lines = ()
        if len(lines) >= 2:
            return int(lines[0])
        await asyncio.sleep(.08)


async def visit(browser, profile, preview, stopped, work):
    import aiohttp
    import playtest
    port = await debug_port(browser, profile, stopped)
    if not port or stopped() or playtest.listens(port) not in browser.pids():
        return None
    async with aiohttp.ClientSession() as session:
        async with session.get(f'http://127.0.0.1:{port}/json/list', allow_redirects=False) as response:
            pages = [p['id'] for p in await response.json() if p['type'] == 'page' and p['url'] == 'about:blank']
        if len(pages) != 1 or not re.fullmatch('[a-zA-Z0-9-]+', pages[0]) or not preview.ready():
            return None
        async with session.ws_connect(f'ws://127.0.0.1:{port}/devtools/page/{pages[0]}', max_msg_size=32_000_000) as socket:
            return await work(socket, f'http://127.0.0.1:{preview.port}/')


def browse(preview, stopped, work, seconds):
    """A browser of its own, without a window, his sign-ins or the internet. None when it could not be used."""
    import aiohttp
    import playtest
    import workers
    exe = playtest.browser()
    if not exe or stopped():
        return None
    try:
        with tempfile.TemporaryDirectory(prefix='TerpPilot-check-', ignore_cleanup_errors=True) as temp:
            profile = Path(temp) / 'profile'
            args = [exe, '--headless=new', '--disable-gpu', '--mute-audio', '--disable-sync', '--disable-extensions',
                    '--disable-background-networking', '--no-first-run', '--no-default-browser-check', '--window-size=1100,800',
                    '--disable-quic', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp',
                    '--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1', '--proxy-server=http://127.0.0.1:0',
                    f'--proxy-bypass-list=<-loopback>;127.0.0.1:{preview.port}',
                    '--remote-debugging-port=0', f'--user-data-dir={profile}', 'about:blank']
            browser = playtest.Running(args, temp, Path(temp) / 'browser.log', env=workers.plain_env())
            try:
                return asyncio.run(asyncio.wait_for(visit(browser, profile, preview, stopped, work), seconds))
            finally:
                browser.stop(kindly=0)
                browser.p.wait(timeout=2)
    except (aiohttp.ClientError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None


def inspect(preview, wish, stopped):
    return browse(preview, stopped, lambda socket, url: Tab(socket, url, stopped).try_one(wish), 12) or Result()
