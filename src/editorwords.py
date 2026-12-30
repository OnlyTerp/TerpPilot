"""Single, complete Unity / Unreal requests. No menu, script, path or class names from the planner."""
import re

import enginewords as say


SHAPES = 'cube|sphere|capsule|cylinder|plane|quad'
PARTS = 'rigid ?body|box ?collider|sphere ?collider|capsule ?collider|camera|light|audio ?source'
VALUES = {
    'mass': 'mass', 'gravity': 'gravity', 'use gravity': 'gravity', 'kinematic': 'kinematic',
    'is kinematic': 'kinematic', 'is trigger': 'trigger', 'trigger': 'trigger', 'radius': 'radius',
    'field of view': 'fov', 'fov': 'fov', 'intensity': 'intensity', 'brightness': 'intensity',
    'range': 'range', 'volume': 'volume', 'pitch': 'pitch', 'attenuation radius': 'attenuation',
    'position': 'position', 'location': 'position', 'scale': 'scale', 'rotation': 'rotation',
}
TEXTURES = {'mip maps': 'mipmaps', 'mipmaps': 'mipmaps', 'mip mapping': 'mipmaps', 'mipmapping': 'mipmaps',
            'read write': 'readable', 'readability': 'readable', 's rgb': 'srgb', 'srgb': 'srgb'}
BOOL = {'on': 1, 'off': 0, 'true': 1, 'false': 0, 'enabled': 1, 'disabled': 0, 'yes': 1, 'no': 0}
SELECTED = re.compile(r'it|this|that|(?:the |this )?(?:selected|selection)(?: game ?object| actor| object| one)?|(?:this|that) (?:one|actor|object|game ?object)')
NAME = r'[a-z0-9]+(?: [a-z0-9]+){0,5}'


def label(text, target=False):
    if target and SELECTED.fullmatch(text):
        return '@'
    text = re.sub(r'^(?:the |my )?(?:(?:game ?object|object|actor) (?:called |named )?)?', '', text)
    if not re.fullmatch(NAME, text) or re.search(r'\b(?:and|then|file|window|folder|script|tab|monitor|email|please)\b', text):
        return ''
    result = ''.join(x.capitalize() for x in text.split())
    return result if len(result) <= 64 else ''


def vector(text):
    # Keep all three numbers; don't turn a partial coordinate into an edit.
    axes = re.findall(r'\b[xyz]\b', text)
    if axes and axes != ['x', 'y', 'z']:
        return None
    text = re.sub(r'\b(?:x|y|z|by|and|units?|degrees?|equals)\b', ' ', text)
    text = re.sub(r'\b(' + '|'.join(say.TENS) + r') (' + '|'.join(list(say.SMALL)[1:10]) + r')\b',
                  lambda m: str(say.TENS[m[1]] + say.SMALL[m[2]]), text)
    parts = re.split(r'\s+(?!point\b|half\b)(?<!minus )(?<!negative )(?<!point )', ' '.join(text.split()))
    if len(parts) == 3:
        values = [say.number(p) for p in parts]
        if all(n is not None and abs(n) <= 1000000 for n in values):
            return dict(zip('xyz', values))


def setting(text, unity):
    text = re.sub(r"\bfield of view\b", 'fov', text)
    text = re.sub(r"\b(istrigger|iskinematic|usegravity)\b", lambda m: {'istrigger': 'trigger', 'iskinematic': 'kinematic', 'usegravity': 'gravity'}[m[1]], text)
    text = re.sub(r"['’]s (?:point )?light (?=range|intensity|brightness)", ' ', text)
    text = re.sub(r"['’]s (?:texture |audio ?source |rigid ?body |box ?collider )", ' ', text)
    text = re.sub(r'^how heavy is ', 'what is the mass of ', text)
    text = re.sub(r'^(?:turn|bump|raise|lower|bring|dial) (.+?)(?: up| down)? to ', r'set \1 to ', text)
    text = re.sub(r'^set (.+?) to (?:be )?a trigger$', r'make \1 a trigger', text)
    text = re.sub(r'^make (.+?) a trigger$', r'make \1 trigger', text)
    text = re.sub(r"(?<!what)['’]s\b", '', text)
    text = re.sub(r'\b(?:world )?position\b', 'position', text)
    text = re.sub(r'\b(?:turn|switch) (.+?) (off|on) (on|for) ', r'turn \2 \1 \3 ', text)
    text = re.sub(r'\b(?:turn|switch) (.+?) (off|on)$', r'turn \2 \1', text)
    def parts(what):
        if m := re.fullmatch(r'(.+?) (?:of|for|on) (.+)', what):
            prop, name = m.groups()
        elif m := re.fullmatch(r"(.+?) (" + '|'.join(VALUES) + ')', what):
            name, prop = m.groups()
        else:
            name, prop = 'it', what
        prop = re.sub(rf'^(?:the |its )?(?:(?:{PARTS}|point light|audio) )?', '', prop)
        name = re.sub(r'^(?:the )?(?:rigid ?body|audio ?source|box ?collider) (?:on|of) ', '', name)
        key = VALUES.get(prop)
        # Strip only redundant component words, never the Camera in "Main Camera".
        qualifier = {'mass': 'rigid ?body', 'gravity': 'rigid ?body', 'kinematic': 'rigid ?body',
                     'trigger': '(?:(?:box|sphere|capsule) ?)?collider',
                     'radius': 'sphere ?collider', 'pitch': 'audio(?: ?source)?', 'volume': 'audio(?: ?source)?'}
        if key in qualifier:
            name = re.sub(r' (?:' + qualifier[key] + ')(?: component)?$', '', name)
        return label(name, True), key

    read = re.fullmatch(r"(?:what(?: is|'s)|read|tell me|show me|get|check)(?: the)? (.+)", text)
    if read:
        what, value = read[1], ''
    elif m := re.fullmatch(r'(?:set|change|adjust|make|put)(?: the)? (.+?) (?:to |at |= |be )(.+)', text):
        what, value = m.groups()
    elif m := re.fullmatch(r'(?:turn|switch) (on|off) (?:the )?(.+)', text):
        value, what = m.groups()
    elif m := re.fullmatch(r'(enable|disable|uncheck|untick|tick) (?:the )?(.+)', text):
        what, value = m[2], 'on' if m[1] in ('enable', 'tick') else 'off'
    elif m := re.fullmatch(r'(?:(?:turn|switch|set|make) )?(.+) (on|off|true|false)', text):
        what, value = m.groups()
    elif m := re.fullmatch(r'(?:make|set) (.+?) (?:to |to be )?(?:a )?(kinematic|trigger)', text):
        what, value = m[1] + ' ' + m[2], 'on'
    elif m := re.fullmatch(rf'(?:set|change|make) (.+?) (?:at )?({say.NUM})', text):
        what, value = m.groups()
    else:
        return None
    texture = '|'.join(TEXTURES)
    if m := re.fullmatch(rf'({texture}) (?:on|for|of) (?:the )?(.+?)(?: texture| image| png)?|(.+?) (?:texture )?({texture})', what):
        prop = TEXTURES[m[1] or m[4]]
        name = label(re.sub('^texture ', '', m[2] or m[3]))
        if name and (unity or prop == 'srgb') and (read or value in BOOL):
            return dict(op='texture' if not read else 'inspectTexture', name=name, field=prop, value=BOOL.get(value, 0))
        return None
    name, field = parts(what)
    if not name or not field or (field == 'attenuation' if unity else field not in ('intensity', 'attenuation', 'fov', 'position', 'scale', 'rotation')):
        return None
    if read:
        return dict(op='get', name=name, field=field)
    if field in ('position', 'rotation', 'scale'):
        if xyz := vector(value):
            return dict(op='transform', name=name, field=field, **xyz)
    elif field in ('gravity', 'kinematic', 'trigger'):
        if value in BOOL:
            return dict(op='set', name=name, field=field, value=BOOL[value])
    elif (n := say.number(re.sub(r' (?:degrees?|kg|kilograms?|units?)$', '', value))) is not None and abs(n) <= 1000000:
        return dict(op='set', name=name, field=field, value=n)


def parse(text, which):
    text = re.sub(r'(?i)\bread/write\b', 'read write', text)
    if len(text) > 220 or any(c in text for c in '/\\;`{}'):
        return None
    unity = which == 'unity'
    t = say.clear(text)
    t = re.sub(rf'^(?:(?:hey |in )?{which}(?: engine)? |please |okay |ok |(?:can|could|would) you (?:please )?)+', '', t)
    t = re.sub(rf'(?: (?:in {which}(?: engine)?|please|for me|right now|now|in the editor))+$', '', t)
    t = re.sub(r'^(?:show me|pull up) (?:the )?(?=(?:latest|most recent|last) (?:compiler|compile|console) error)', 'show the ', t)
    t = re.sub(r'^change the name (?:of (.+?) )?to ', lambda m: 'rename ' + (m[1] or 'it') + ' to ', t)
    t = re.sub(r'^(?:load|open) up ', 'open ', t)
    t = re.sub(r'^kick off (?:a |the )?(?=windows build)', '', t)
    t = re.sub(r'^(?:slap|stick|tack) ', 'attach ', t)
    t = re.sub(r'^(?:throw in|drop in) ', 'add ', t)
    t = re.sub(r' (?:in )?(?:and )?(?:name|call) (?:it|that|this) ', ' named ', t)
    t = re.sub(r' to the (left|right)$', r' \1', t)
    full = lambda pattern: re.fullmatch(pattern, t)
    if full(rf'(?:install|add|enable|set up) (?:your |the |terppilot )?(?:(?:{which}|editor) )?helper(?: (?:here|in this project))?'):
        return dict(op='install')
    if full(r'(?:remove|take out|take) your (?:editor )?helper(?: out)?(?: (?:of|from) this project)?'):
        return dict(op='remove')
    if full(r'(?:enter|start|go into|switch to|begin) (?:play ?mode|play in editor|pie)|(?:press|hit|click) play|play(?: the scene)?|start playing(?: the (?:project|game))?|start the test') or (t not in ('start', 'test', 'launch', 'try') and (full(say.RUN) or full(say.SCENE))):
        return dict(op='play')
    if full(r'(?:stop|exit|leave|end|quit|stop the|end the) (?:play(?: ?mode| test)?|simulation|play in editor|test|pie)|stop playback') or full(say.STOP) and t not in ('stop it', 'kill it', 'shut it down'):
        return dict(op='stop')
    if full(r"(?:show|read|list|check|tell me|what(?: is|'s| are| was))(?: me| out)? (?:the |my |any )?(?:latest |last |recent |most recent )?(?:console |compiler |compile |compilation |script )?errors?(?: in the console)?|any (?:compiler |console )?errors|what went wrong") or full(say.ERROR):
        return dict(op='errors')
    if full(r'(?:is (?:it|the game) (?:playing|running)|am i in play ?mode)'):
        return dict(op='status')
    if full(r'save (?:the |my |this |the current |the active |current )?(?:scene|level|map)'):
        return dict(op='save')
    if unity and full(r'(?:make |create |give me )?(?:a )?(?:windows |win64 |pc )?build(?: (?:the |this |my )?(?:project|game|scene|player))?(?: for (?:windows|pc|win64))?|(?:export|package) (?:the |my )?game for windows'):
        return dict(op='build')
    if not unity and full(r'(?:build|bake|rebuild) (?:the )?(?:lighting|light ?maps)'):
        return dict(op='lighting')
    if m := full(r'(open|load|switch to|create|make|start|add) (?:a |the )?(new )?(?:scene|level|map) (?:called |named )?(.+)'):
        if name := label(m[3]):
            return dict(op='new' if m[1] in ('create', 'make', 'add', 'start') or m[2] else 'open', name=name)
    if m := full(r'(open|load|switch to) (?:the )?(.+) (?:scene|level|map)'):
        if name := label(m[2]):
            return dict(op='open', name=name)
    if unity:
        if m := full(r'(?:create|make|save) (?:a |a new )?prefab (?:called |named )?(.+?) (?:from|out of) (.+)'):
            if (name := label(m[2], True)) and (other := label(m[1])):
                return dict(op='prefab', name=name, other=other)
        m = full(r'(?:create|make|save) (?:a |a new )?prefab (?:from|of|out of) (.+?)(?: (?:called|named|and call it|and name it) (.+))?')
        if not m:
            m = full(r'(?:save|make|turn|convert) (.+?) (?:as |into )?(?:a |a new )?prefab(?: (?:called |named |as |and call it |and name it )?(.+))?')
        if m and (name := label(m[1], True)) and (not m[2] or label(m[2])):
            return dict(op='prefab', name=name, other=label(m[2] or ''))
    asset = 'prefab' if unity else 'blueprint'
    if m := full(rf'(?:instantiate|spawn|place|add|drop|insert|put|bring) (?:an? |the )?(?:(?:instance|copy) of (?:the )?)?(?:{asset} (.+?)|(.+?) {asset})(?: (?:called|named|as) (.+?))?(?: (?:into|in|to) (?:the |this )?(?:scene|level))?'):
        if (name := label(m[1] or m[2])) and (not m[3] or label(m[3])):
            return dict(op='spawn', name=name, other=label(m[3] or ''))
    if m := full(r'rename (.+?) (?:to|as) (.+)|(?:rename|call|name) (it|this|that) (.+)'):
        if (name := label(m[1] or m[3], True)) and (other := label(m[2] or m[4])):
            return dict(op='rename', name=name, other=other)
    if m := full(r'(?:select|pick|highlight|grab) (.+?)(?: in the hierarchy)?'):
        if m[1] != 'all' and (name := label(m[1], True)):
            return dict(op='select', name=name)
    if unity and (m := full(rf'(?:attach|add|put|give) (?:an? |the )?({PARTS})(?: component)? (?:to|on|onto) (.+)|give (.+?) (?:an? )?({PARTS})(?: component)?|add (.+?) an? ({PARTS})(?: component)?')):
        if name := label(m[2] or m[3] or m[5], True):
            return dict(op='component', name=name, kind=(m[1] or m[4] or m[6]).replace(' ', ''))
    kinds = SHAPES + r'|(?:empty )?(?:game ?object|object)|empty|camera|(?:point )?light' if unity else r'point light|spot light|camera(?: actor)?|player start|static mesh(?: actor)?|target point'
    if m := full(rf'(?:add|create|make|spawn|place|put|drop in|drop) (?:me )?(?:an? |the )?(?:new )?({kinds})(?: (?:in|into|to) the (?:scene|level|hierarchy))?(?: (?:called|named|(?:and )?(?:call|name) it|with the name) (.+?))?(?: (?:in|to|into) (?:the |this )?(?:scene|level|hierarchy))?'):
        kind = re.sub('.*object$|^empty$', 'empty', m[1]).removesuffix(' actor').replace(' ', '')
        if not m[2] or label(m[2]):
            return dict(op='add', name=label(m[2] or m[1]), kind=kind)
    if m := full(r'(move|put|place|position|rotate|scale|translate) (.+?) (?:to |at |by |to position |to coordinates )(.+)'):
        value = re.sub('^(?:world )?(?:position|coordinates) ', '', m[3])
        if (name := label(m[2], True)) and (xyz := vector(value)):
            field = {'rotate': 'rotation', 'scale': 'scale'}.get(m[1], 'position')
            if ' by ' in t or m[1] == 'translate':
                if field != 'position':
                    return None
                field = 'offset'
            return dict(op='transform', name=name, field=field, **xyz)
    if m := full(r'(?:move|shift|nudge|raise|lower|lift) (.+?) (?:by )?(?:(up|down|left|right|forward|back|backwards) (?:by )?(.+?)(?: units?)?|(.+?)(?: units?)? (up|down|left|right|forward|back|backwards)|(.+?) units?)'):
        way = m[2] or m[5] or ('down' if t.startswith('lower') else 'up' if t.startswith(('raise', 'lift')) else '')
        n = say.number(m[3] or m[4] or m[6])
        if way and n is not None and 0 < n <= 1000000 and (name := label(m[1], True)):
            right, up, forward = ('x', 'y', 'z') if unity else ('y', 'z', 'x')
            axis = right if way in ('right', 'left') else up if way in ('up', 'down') else forward
            xyz = dict(x=0, y=0, z=0)
            xyz[axis] = n if way in ('up', 'right', 'forward') else -n
            return dict(op='transform', name=name, field='offset', **xyz)
    return setting(t, unity)
