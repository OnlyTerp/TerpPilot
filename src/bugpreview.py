"""An uncaught exception in a paired, local development tab. Never fetch a URL from an error."""
import asyncio
import re
from pathlib import Path
from urllib.parse import urlsplit, urljoin

import psutil

import bugcause
from bugmate import Seen, Source, Uncertain, CHANGED
import playtest
import pointfix
import privacy
import webspot


def exception(details, url):
    """Only a same-origin stack frame can name a local file."""
    description = details.get('exception', {}).get('description', '')
    when = bugcause.diagnose(description)
    if not when and description.startswith('SyntaxError: ') and details.get('url') and isinstance(details.get('lineNumber'), int):
        when = bugcause.Fault(details['url'], details['lineNumber'] + 1, 'SyntaxError', description.partition(': ')[2])
    if not when or not when.file.startswith(urljoin(url, '/')):
        return None
    path = urlsplit(when.file)
    if path.query or path.fragment or '..' in path.path.split('/') or not re.fullmatch(r'/[\w./-]+\.[cm]?js', path.path):
        return None
    return bugcause.Fault(path.path[1:], when.line, when.kind, when.message)


async def console(port, url, tab=None, rerun=None, check=None):
    errors, failed, loaded = [], False, False
    async with webspot.target(port, url, tab=tab) as (page, socket):
        async def receive():
            nonlocal failed, loaded
            message = await socket.receive_json()
            method = message.get('method')
            if method == 'Runtime.exceptionThrown':
                errors.append(exception(message['params']['exceptionDetails'], url))
            elif webspot.error(message):
                failed = True
            elif method == 'Page.loadEventFired':
                loaded = True
            return message

        async def call(method, **params):
            await socket.send_json(dict(id=1, method=method, params=params))
            while True:
                message = await receive()
                if message.get('id') == 1:
                    if 'error' in message:
                        raise Uncertain('I could not read the development tab.')
                    return message.get('result', {})

        async def focused():
            state = await call('Runtime.evaluate', expression='document.hasFocus() && location.href', returnByValue=True)
            if state.get('result', {}).get('value') != url:
                raise Uncertain(CHANGED)

        await focused()
        await call('Page.enable')
        await call('Runtime.enable')
        await call('Log.enable')
        tree = (await call('Page.getResourceTree'))['frameTree']
        frame = tree['frame']
        if frame['url'] != url:
            raise Uncertain(CHANGED)
        if rerun:
            await focused()
            check()
            if Source.load(rerun[0]) != rerun[1]:
                raise Uncertain(CHANGED)
            errors.clear()
            failed = loaded = False
            # The loader constraint makes navigation between the check and reload a refusal.
            await call('Page.reload', ignoreCache=True, loaderId=frame['loaderId'])
            while not loaded:
                await receive()
            await asyncio.sleep(.35)           # drain console events queued just after onload
            tree = (await call('Page.getResourceTree'))['frameTree']
            if tree['frame']['url'] != url or frame['loaderId'] == tree['frame']['loaderId']:
                raise Uncertain(CHANGED)
            frame = tree['frame']
        fault = errors[-1] if errors else None
        if not rerun and not fault:
            return None
        script = urljoin(url, '/' + (rerun[0].fault if rerun else fault).file)
        if not any(r['url'] == script and r['type'] == 'Script' and not r.get('failed') and r.get('contentSize', 0) < 512_000 for r in tree.get('resources', [])):
            raise Uncertain('I could not identify the source loaded by this tab.')
        content = await call('Page.getResourceContent', frameId=frame['id'], url=script)
        if content.get('base64Encoded') or not content.get('content'):
            raise Uncertain('I could not check the loaded script.')
        await focused()
        return page, fault, failed or bool(errors), content['content']


def read(*args):
    try:
        return asyncio.run(asyncio.wait_for(console(*args), 7))
    except (OSError, ValueError, KeyError, TypeError):
        raise Uncertain('I could not check that development tab.') from None


def inspect(window, original=None):
    port = pointfix.port()
    if not port:
        return None
    window.read()
    url = getattr(window, 'url', '') or ''
    if not re.fullmatch(r'http://(?:127\.0\.0\.1|localhost):\d{1,5}/[\w./-]*', url) or privacy.names.hides(url=url):
        return None
    pid = playtest.listens(urlsplit(url).port)
    if not pid or not (got := playtest.of_program(pid)):
        return None
    folder = Path(got[0])
    if result := read(port, url):
        page, fault, _, content = result
        identity = window.at['window_id'], pid, psutil.Process(pid).create_time()
        seen = Seen(fault, folder, identity, browser=(port, url, page))
        source = Source.load(seen)
        if source and (original or source).text.removeprefix('\ufeff') == content:
            return seen
        return Seen(fault, None, identity)


class Preview:
    success = 'I reloaded the same page and verified the corrected script loaded without a console error.'

    def __init__(self, seen):
        self.seen = seen
        self.card = 'Reload the development tab at ' + seen.browser[1]

    def run(self, source, check):
        _, error, failed, content = read(*self.seen.browser, (self.seen, source), check)
        check()
        if source.text.removeprefix('\ufeff') != content or Source.load(self.seen) != source:
            raise Uncertain(CHANGED)
        return error, failed

    def reproduces(self, source, check):
        return self.run(source, check)[0] == self.seen.fault

    def proves(self, source, check):
        return not self.run(source, check)[1]
