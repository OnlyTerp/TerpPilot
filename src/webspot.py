"""Read one focused development tab. No navigation, clicks, page writes or requests to URLs supplied by the page."""
import asyncio
import base64
import json
import re
import urllib.parse
from collections import deque
from contextlib import asynccontextmanager

import aiohttp

import pc
import privacy


# A label he named is stronger than the selection, and that is stronger than the mouse.
# After the change we go by identity, not by where he has moved the mouse meanwhile.
LOOK = r'''({name, previous, url, button, layout}) => {
  if (location.href !== url || document.hidden || !document.hasFocus()) return null;
  const flat = s => (s || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const visible = e => {
    const r = e.getBoundingClientRect();
    return r.width && r.height && r.right > 0 && r.bottom > 0 && r.x < innerWidth && r.y < innerHeight && getComputedStyle(e).visibility === 'visible';
  };
  const one = xs => xs.length === 1 ? xs[0] : null;
  const label = e => (e.getAttribute('aria-label') || e.getAttribute('alt') || e.innerText || '').trim().slice(0,180);
  const controls = 'button,a,[role="button"],label,h1,h2,h3,h4,h5,h6,p,li,span,img,small,strong';
  let e;
  if (previous) {
    const xs = Array.from(document.getElementsByTagName(previous.tag)).filter(visible);
    const same = xs.filter(x => previous.id ? previous.id === x.id : previous.classes.length && previous.classes.every(c=>x.classList.contains(c)));
    e = one(same) || one(xs.filter(x=>label(x) === previous.text));
    if (!e && !previous.id && !previous.classes.length) e = one(xs);
  } else if (name) {
    const xs = Array.from(document.querySelectorAll(controls)).filter(x=>visible(x) && flat(label(x)) === flat(name));
    e = one(xs.filter(x=>!xs.some(p=>p!==x && p.contains(x))));
  } else {
    const s = getSelection();
    if (s && !s.isCollapsed && s.rangeCount === 1) {
      e = s.getRangeAt(0).commonAncestorContainer;
      if (e.nodeType !== 1) e = e.parentElement;
    } else e = Array.from(document.querySelectorAll(':hover')).at(-1);
  }
  if (button && e) e = e.closest('button,[role="button"],a');
  if (!e || !visible(e) || e.closest('input,textarea,select,[contenteditable],iframe') || e.matches('html,body')) return null;
  const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  // A close-up following only the button would look identical after moving it under its neighbour.
  const pad = layout ? 120 : 16;
  const x = Math.max(0,Math.floor(r.x)-pad), y = Math.max(0,Math.floor(r.y)-pad);
  const w = Math.min(innerWidth-x,Math.ceil(r.right)-x+pad,1100), h = Math.min(innerHeight-y,Math.ceil(r.bottom)-y+pad,720);
  const privateBox = Array.from(document.querySelectorAll('input,textarea,[contenteditable],iframe')).some(f=>{
    const b = f.getBoundingClientRect(); return b.right>x && b.bottom>y && b.x<x+w && b.y<y+h && visible(f);
  });
  const styles = {};
  for (const k of 'display position color backgroundColor fontSize fontWeight lineHeight textAlign whiteSpace width height padding margin gap border borderRadius flexDirection gridTemplateColumns overflow'.split(' ')) styles[k] = cs[k].slice(0,100);
  let component='', file='', line=0, stack='';
  const v=e.__vueParentComponent?.type;
  if (v) { component=v.name || v.__name; file=v.__file; }
  let fiber=e[Object.keys(e).find(k=>k.startsWith('__reactFiber$'))];
  for (let n=0; fiber && n<18; n++,fiber=fiber.return) {
    const owner=fiber._debugOwner?.type || fiber.type;
    if (!component && owner) component=owner.displayName || owner.name;
    if (!file && fiber._debugSource) {file=fiber._debugSource.fileName; line=fiber._debugSource.lineNumber;}
    if (!stack && fiber._debugStack) stack=String(fiber._debugStack.stack || '').slice(0,1600);
  }
  const errors=performance.getEntriesByType('resource').filter(x=>x.responseStatus>=400).slice(-6).map(x=>`${x.responseStatus} ${new URL(x.name).pathname.slice(0,160)}`);
  return {tag:e.localName, id:e.id.slice(0,80), classes:Array.from(e.classList).slice(0,12).map(c=>c.slice(0,90)), text:label(e),
          component:String(component||'').slice(0,90),file:String(file||'').slice(-500),line,stack,styles,errors,
          viewport:[innerWidth,innerHeight],rect:[r.left,r.top,r.width,r.height].map(Math.round),
          clip:privateBox ? null : {x:x+scrollX,y:y+scrollY,width:w,height:h,scale:1}};
}'''


def mapped(data, row, column):
    """The closest preceding segment on this generated line, per source map v3. Never open a path from the map."""
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
    index = original = 0
    best = None
    for n, line in enumerate(data['mappings'].split(';', row), 1):
        if n > row:
            break
        generated = 0
        for segment in line.split(','):
            values, shift, number = [], 0, 0
            for char in segment:
                value = alphabet.index(char)
                number |= (value & 31) << shift
                if value & 32:
                    shift += 5
                    if shift > 35:
                        return None
                else:
                    values.append(-(number >> 1) if number & 1 else number >> 1)
                    shift = number = 0
            if not values:
                continue
            generated += values[0]
            if n == row and generated >= column:
                break
            if len(values) < 4:
                best = None
                continue
            index += values[1]
            original += values[2]
            if n == row and 0 <= index < len(data['sources']):
                best = str(data['sources'][index]), original + 1
    return best


async def dev_location(call, item, url):
    # Development builds of React 19 have a creation stack instead of _debugSource.
    stack = item.pop('stack')
    m = re.search(r'((?:https?://|webpack-internal:///)[^\s()]+?):(\d+):(\d+)', stack)
    if not m or item['file']:
        return
    script, row, col = m[1], int(m[2]), int(m[3])
    item['file'] = urllib.parse.unquote(urllib.parse.urlsplit(script).path)
    if not script.startswith(urllib.parse.urljoin(url, '/')) or '/node_modules/' in script:
        return
    # Only cached resources from this tab. In particular, never fetch a sourceMappingURL.
    tree = (await call('Page.getResourceTree')).get('frameTree', {})
    if not any(r['url'] == script and r.get('contentSize', 0) < 2_000_000 for r in tree.get('resources', [])):
        return
    code = (await call('Page.getResourceContent', frameId=tree['frame']['id'], url=script)).get('content', '')
    match = re.search(r'//# sourceMappingURL=data:application/json[^,\n]{0,80};base64,([a-zA-Z0-9+/=]+)', code)
    if match and len(match[1]) < 1_000_000:
        try:
            answer = mapped(json.loads(base64.b64decode(match[1])), row, col)
        except (ValueError, IndexError, KeyError, TypeError, AttributeError):
            return
        if answer:
            item['file'], item['line'] = answer


def error(event):
    p = event.get('params', {})
    method = event.get('method')
    if method == 'Runtime.consoleAPICalled' and p['type'] == 'error':
        return ' '.join(str(a.get('value', a.get('description', '')))[:180] for a in p['args'][:3])
    if method == 'Runtime.exceptionThrown':
        ex = p['exceptionDetails']
        return ex.get('exception', {}).get('description', ex.get('text', '')).split('\n')[0]
    if method == 'Log.entryAdded' and p['entry']['level'] == 'error':
        entry = p['entry']
        return entry['text'] + ' ' + urllib.parse.urlsplit(entry.get('url', '')).path
    return ''


@asynccontextmanager
async def target(port, url, previous=None, tab=None):
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'http://127.0.0.1:{port}/json/list', allow_redirects=False) as reply:
                pages = [x for x in await reply.json() if x.get('type') == 'page' and x.get('url') == url]
            if len(pages) != 1 or not re.fullmatch('[a-zA-Z0-9-]+', pages[0]['id']):
                raise pc.Trouble('Keep just one copy of that page open in the preview browser')
            page = pages[0]['id']
            if (previous and previous['tab'] != page) or (tab and tab != page):
                raise pc.Trouble('The preview tab changed')
            async with session.ws_connect(f'ws://127.0.0.1:{port}/devtools/page/{page}', max_msg_size=8_000_000) as socket:
                yield page, socket
    except aiohttp.ClientError as e:
        raise pc.Trouble('I could not read that preview. Check the local browser debugging port and keep the page in front') from e


async def read(port, url, name, button, previous, picture, tab, layout):
    errors = deque(maxlen=6)
    async with target(port, url, previous, tab) as (page, socket):
        async def call(method, **params):
            await socket.send_json(dict(id=1, method=method, params=params))
            while True:
                msg = await socket.receive_json()
                if msg.get('id') == 1:
                    return msg.get('result', {})
                if text := error(msg):
                    errors.append(re.sub(r'\?\S+', '', text[:240]))
        if tab:
            active = await call('Runtime.evaluate', expression='document.hasFocus() && location.href', returnByValue=True)
            if active.get('result', {}).get('value') != url:
                raise pc.Trouble('The preview tab changed')
            return
        await call('Runtime.enable')
        await call('Log.enable')
        args = json.dumps(dict(name=name, button=button, previous=previous, url=url, layout=layout))
        result = await call('Runtime.evaluate', expression=f'({LOOK})({args})', returnByValue=True, timeout=800)
        item = result.get('result', {}).get('value')
        if not item:
            raise pc.Trouble('Point at one visible item or select its text in the preview, then ask again')
        await dev_location(call, item, url)
        item['tab'] = page
        item['errors'] = list(dict.fromkeys(item['errors'] + list(errors)))[:10]
        clip = item.pop('clip')
        if picture and clip and not privacy.secret(item['text']):
            shot = await call('Page.captureScreenshot', format='png', clip=clip)
            still = await call('Runtime.evaluate', expression='document.hasFocus() && location.href', returnByValue=True)
            if still.get('result', {}).get('value') != url:
                raise pc.Trouble('The preview changed while I was looking')
            if shot.get('data'):
                picture.write_bytes(base64.b64decode(shot['data']))
        return item


def capture(port, url, name='', button=False, *, previous=None, picture=None, tab=None, layout=False):
    try:
        return asyncio.run(asyncio.wait_for(read(port, url, name, button, previous, picture, tab, layout), 4))
    except (aiohttp.ClientError, OSError, ValueError, TypeError, KeyError) as e:
        raise pc.Trouble('I could not read that preview. Check the local browser debugging port and keep the page in front') from e
