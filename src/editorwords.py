"""Direct editor requests. A sentence is accepted only if every clause is understood."""
import re

import enginewords as say


SHAPES = 'cube|sphere|capsule|cylinder|plane|quad'
PARTS = 'rigid ?body|box ?collider|sphere ?collider|capsule ?collider|camera|light|audio ?source|particle ?system'
VALUES = {
    'mass': 'mass', 'gravity': 'gravity', 'use gravity': 'gravity', 'kinematic': 'kinematic',
    'is kinematic': 'kinematic', 'is trigger': 'trigger', 'trigger': 'trigger', 'radius': 'radius',
    'field of view': 'fov', 'fov': 'fov', 'intensity': 'intensity', 'brightness': 'intensity',
    'range': 'range', 'volume': 'volume', 'pitch': 'pitch', 'attenuation radius': 'attenuation',
    'strength': 'intensity', 'power': 'intensity', 'view angle': 'fov',
    'uniform scale': 'scale', 'world position': 'position', 'world location': 'position',
    'play rate': 'speed', 'speed scale': 'speed', 'particle lifetime': 'lifetime', 'particle amount': 'amount',
    'label': 'text', 'ui text': 'text', 'display text': 'text', 'button text': 'text',
    'position': 'position', 'location': 'position', 'scale': 'scale', 'rotation': 'rotation',
    'size': 'scale', 'material': 'material', 'text': 'text', 'caption': 'text', 'label text': 'text',
    'simulation speed': 'speed', 'playback speed': 'speed', 'speed': 'speed', 'time dilation': 'speed',
    'movement speed': 'speed', 'move speed': 'speed', 'walk speed': 'speed',
    'max particles': 'amount', 'maximum particles': 'amount', 'particle count': 'amount', 'amount': 'amount',
    'start lifetime': 'lifetime', 'lifetime': 'lifetime', 'energy': 'intensity', 'zoom': 'zoom',
    'wait time': 'wait_time', 'delay': 'wait_time', 'autostart': 'autostart', 'auto start': 'autostart',
}
TEXTURES = {'mip maps': 'mipmaps', 'mipmaps': 'mipmaps', 'mip mapping': 'mipmaps', 'mipmapping': 'mipmaps',
            'read write': 'readable', 'readability': 'readable', 's rgb': 'srgb', 'srgb': 'srgb'}
BOOL = {'on': 1, 'off': 0, 'true': 1, 'false': 0, 'enabled': 1, 'disabled': 0, 'yes': 1, 'no': 0}
SELECTED = re.compile(r'it|its|this|that|(?:the |this )?(?:selected|selection)(?: game ?object| actor| object| node| one)?|(?:this|that) (?:one|actor|object|node|game ?object)')
NAME = r'[a-z0-9]+(?: [a-z0-9]+){0,5}'
# None of these is part of a name. Behind one stands more of the request ("dungeon 04 from the template"), it points at something ("this variable"),
# or it is no thing in the scene ("the crate prefab", "the viewport size").
NONE = re.compile(r'^an? |\b(?:and|then|file|window|folder|script|tab|monitor|email|please|with|without|using|named|called|into|onto|at|as|to|from|for|in|inside|on|by|of|off|under|over|behind|above|below|beside|near|next|like|but|except|instead|so|that|'
                  r'this|these|those|his|her|their|its|my|your|viewport|resolution|prefabs?|blueprints?|variables?|functions?|templates?|assets?|class)\b')
EDGE = re.compile(r'(?:the )?(?:(?:left|right|top|bottom|upper|lower|outer|inner|near|far)(?: hand)? )*(?:edges?|corners?|sides?|ends?|cent(?:er|re)|middle|pivot|origin|base)')


# Descriptions have a separate wire spelling: they must never become guessed names.
KINDS = SHAPES + '|sprite|point light|spot light|light|camera|mesh|object|one|actor|node'
SIDE = r'left|right|top|bottom|highest|lowest|upper|lower'
TINT = r'red|green|blue'
DESCRIPTOR = rf'(?:(?:{SIDE})(?: ?most| hand| side)? (?:(?:{TINT}) )?|(?:{TINT}) )(?:{KINDS})'


def description(t):
    t = re.sub(r'\b(left|right)(?: ?most| hand| side)\b', r'\1', t)
    t = re.sub(rf'(.+?) (?:over )?(?:on|at|to) (?:the )?({SIDE})$', r'\2 \1', t)
    if m := re.fullmatch(rf'(?:({SIDE}) )?(?:({TINT}) )?({KINDS})', t):
        if m[1] or m[2]:
            side = {'highest': 'top', 'upper': 'top', 'lowest': 'bottom', 'lower': 'bottom'}.get(m[1], m[1])
            kind = m[3].replace(' ', '')
            return f"#{side or ''}:{kind}:{m[2] or ''}"


def label(text, target=False):
    if target and (SELECTED.fullmatch(text) or re.fullmatch(say.THIS + '|his|their', text)):
        return '@'
    text = re.sub(r'^(?:the |my )', '', text)
    if target:
        if text in ('other one', 'other') or re.fullmatch(rf'other (?:{KINDS})', text):
            return '#other:' + text.partition(' ')[2].replace(' ', '')
        if by := description(text):
            return by
        # A name in apposition is a second constraint, not a fallback if the
        # description points elsewhere. Keep both until the editor can check.
        if m := re.fullmatch(rf'({DESCRIPTOR}) (?:(?:which is|called|named) )?(.+)|(.+?) (?:the )?({DESCRIPTOR})', text):
            by = description(m[1] or m[4])
            name = label(m[2] or m[3])
            return by + '|' + name if by and name else ''
        text = re.sub(r'^(?:(?:[a-z0-9]+ ){0,3}(?:camera|light|sprite|mesh|button|label|effect|particle system|particles|game ?object|object|actor|node) (?:called|named) |(?:game ?object|object|actor|node) )', '', text)
        text = re.sub(r' (?:game ?object|object|actor|node)$', '', text)
    if re.search(r'\b(?:send|delete|publish|push|build|save|mail|browser|screen|desktop|computer|application|report|page|not|never)\b', text):
        return ''
    if not re.fullmatch(NAME, text) or NONE.search(text):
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


def subject(what):
    """'Its mass', 'mass on Box', 'Box's Rigidbody mass' use the same field table."""
    what = re.sub(r"['’]s\b", '', what.removeprefix('the '))
    what = re.sub(r'^(?:its |his |her )(?=.+ (?:of|on|for) )', '', what)
    if m := re.fullmatch(rf'(?:(?:{PARTS}|particle|particles|particle effect|point light|audio) )?(' + '|'.join(VALUES) + r') (?:of|for|on) (.+)', what):
        prop, name = m.groups()
    elif what in VALUES:
        name, prop = 'it', what
    elif m := re.fullmatch(r'(.+?) (' + '|'.join(VALUES) + ')', what):
        name, prop = m.groups()
    else:
        name, prop = 'it', what
    prop = re.sub(rf'^(?:the |its )?(?:(?:{PARTS}|point light|audio) )?', '', prop) if prop not in VALUES else prop
    name = re.sub(r'^(?:the )?(?:rigid ?body|audio ?source|box ?collider) (?:on|of) ', '', name)
    key = VALUES.get(prop)
    qualifier = {'mass': 'rigid ?body', 'gravity': 'rigid ?body', 'kinematic': 'rigid ?body',
                 'trigger': '(?:(?:box|sphere|capsule) ?)?collider',
                 'radius': 'sphere ?collider', 'pitch': 'audio(?: ?source)?', 'volume': 'audio(?: ?source)?'}
    for field in ('speed', 'lifetime', 'amount'):
        qualifier[field] = 'particles?|particle ?system|particle effect|effect|emitter'
    if key == 'speed':
        name = re.sub(r'^(?:(?:particle )?playback of |particle ?system |particle effect |particles )', '', name)
    if key in qualifier:
        name = re.sub(r' (?:' + qualifier[key] + ')(?: component)?$', '', name)
    return label(name, True), key


def setting(text, which):
    unity = which == 'unity'
    text = re.sub(r"\bfield of view\b", 'fov', text)
    text = re.sub(r"\b(istrigger|iskinematic|usegravity)\b", lambda m: {'istrigger': 'trigger', 'iskinematic': 'kinematic', 'usegravity': 'gravity'}[m[1]], text)
    text = re.sub(r"['’]s (?:point )?light (?=range|intensity|brightness)", ' ', text)
    text = re.sub(r"['’]s (?:texture |audio ?source |rigid ?body |box ?collider )", ' ', text)
    text = re.sub(r'^how heavy is ', 'what is the mass of ', text)
    text = re.sub(r'^(?:turn|bump|raise|lower|increase|decrease|boost|reduce|bring|dial) (.+?)(?: up| down)? to ', r'set \1 to ', text)
    text = re.sub(r'^set (.+?) to (?:be )?a trigger$', r'make \1 a trigger', text)
    text = re.sub(r'^make (.+?) a trigger$', r'make \1 trigger', text)
    text = re.sub(r"(?<!what)['’]s\b", '', text)
    text = re.sub(r'\b(?:world )?position\b', 'position', text)
    text = re.sub(r'\b(?:turn|switch) (.+?) (off|on) (on|for) ', r'turn \2 \1 \3 ', text)
    text = re.sub(r'\b(?:turn|switch) (.+?) (off|on)$', r'turn \2 \1', text)
    text = re.sub(r'\buse of gravity\b', 'gravity', text)
    text = re.sub(r'^set (.+?) (?:rigid ?body )?to (?:be )?kinematic$', r'make \1 kinematic', text)

    read = re.fullmatch(r"(?:what(?: is|'s)|read|tell me|show me|get|check)(?: the)? (.+)", text)
    if read:
        what, value = read[1], ''
    elif m := re.fullmatch(r'(?:set|reset|switch|change|adjust|update|make|put)(?: the)? (.+?) (?:to |at |= |be )(.+)', text):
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
    name, field = subject(what)
    if not name or not field:
        return None
    if read:
        return dict(op='get', name=name, field=field)
    if field == 'material':
        asset = label(re.sub(r'^(?:the )?material | material$', '', value))
        return dict(op='material', name=name, other=asset) if asset else None
    if field == 'text':
        return dict(op='text', name=name, text=value)
    if field in ('position', 'rotation', 'scale', 'zoom'):
        if which == 'godot' and field == 'rotation' and (n := say.number(value.removesuffix(' degrees'))) is not None:
            return dict(op='set', name=name, field=field, value=n)
        if field in ('scale', 'zoom') and (n := say.number(value)) is not None:
            return dict(op='transform', name=name, field=field, x=n, y=n, z=n)
        if xyz := coordinates(value, which):
            return dict(op='transform', name=name, field=field, **xyz)
    elif field in ('gravity', 'kinematic', 'trigger', 'autostart'):
        if value in BOOL:
            return dict(op='set', name=name, field=field, value=BOOL[value])
    elif (n := say.number(re.sub(r' (?:degrees?|kg|kilograms?|units?|seconds?|particles?)$', '', value))) is not None and abs(n) <= 1000000:
        return dict(op='set', name=name, field=field, value=n)


def single(t, which):
    unity = which == 'unity'
    t = re.sub(rf'^(?:(?:hey |in )?{which}(?: engine)? |please |okay |ok |(?:can|could|would) you (?:please )?)+', '', t)
    if not re.search(r'\b(?:text|say|read|show|display|caption|label)\b', t):
        t = re.sub(rf'(?: (?:in {which}(?: engine)?|please|for me|right now|now|in the editor))+$', '', t)
    t = re.sub(r'^(?:show me|pull up) (?:the )?(?=(?:latest|most recent|last) (?:compiler|compile|console) error)', 'show the ', t)
    if not re.search(r'\b(?:text|say|read|show|display|caption)\b', t):
        t = re.sub(r'\b(?:exactly|precisely|about|roughly|approximately) (?=\d|minus )', '', t)
        t = re.sub(rf'\b(?:absolute|current) (?=(?:{FIELDS}|scene|level|value|coordinates)\b)', '', t)
        t = re.sub(r'\bexisting (?=(?:[a-z0-9]+ ){0,4}(?:action|input|mapping|blueprint|scene|prefab|material)\b)', '', t)
        t = re.sub(r' (?:exactly|from where(?:ver)? it (?:is|sits|stands)|than it is|nothing (?:precise|exact|too drastic)(?: needed)?|no numbers(?: needed)?)$', '', t)
        t = re.sub(r'(?<=\d) (?:degrees )?absolute(?: coordinates)?$', '', t)
        t = re.sub(r'\b(?:a )?value of (?=\d)', '', t)
        t = re.sub(r'\bcameraactor\b', 'camera actor', t)
        t = re.sub(r'\b(prefab|blueprint) instance\b', r'\1', t)
        t = re.sub(r' (prefab|blueprint|scene)(?: asset)? as (?:an? )?instance (?:labelled|labeled|named|called) ', r' \1 named ', t)
        t = re.sub(r'^(?:cap|limit) (.+?) (?:at|to) ', r'set \1 to ', t)
        t = re.sub(rf'^(?:give|set|make|change) (.+?) (?:to )?(?:an? )?({FIELDS}) (?:of )?(?=-?\d)', r'set \1 \2 to ', t)
        t = re.sub(rf'^(?:set|change|make) (.+?) to (?:an? )?({FIELDS}) of (.+)$', r'set \1 \2 to \3', t)
        t = re.sub(rf'^(?:set|change|make) (.+?) to ({say.NUM}) (brightness|intensity|energy|speed)$', r'set \1 \3 to \2', t)
        t = re.sub(rf"({DESCRIPTOR})'s ({FIELDS}) the ({NAME})$", r'\1 \3 \2', t)
        t = re.sub(rf'^(set|change|make) (.+?) ({FIELDS}) to ({say.NUM}) the ({DESCRIPTOR})$', r'\1 \2 the \5 \3 to \4', t)
    t = re.sub(r'^change the name (?:of (.+?) )?to ', lambda m: 'rename ' + (m[1] or 'it') + ' to ', t)
    t = re.sub(r'^(?:load|open) up ', 'open ', t)
    t = re.sub(r'^kick off (?:a |the )?(?=windows build)', '', t)
    t = re.sub(r'^(?:slap|stick|tack) ', 'attach ', t)
    t = re.sub(r'^(?:throw in|drop in) ', 'add ', t)
    t = re.sub(r'^(?:kick off|fire up) (?:the )?play ?mode(?: for the project)?$', 'enter play mode', t)
    t = re.sub(r"^save (?:the )?(scene|level|map) (?:i'm working on|i have open)$", r'save the \1', t)
    t = re.sub(rf'\b({SHAPES}|camera|point ?light|spot ?light|player ?start|target ?point|text ?render) (?:game ?object|object|actor)\b', r'\1', t)
    t = re.sub(r'\b(?:perspective) camera ', 'camera ', t)
    t = re.sub(r'\b(?:ui|hud) (label|button) ', r'\1 ', t)
    t = re.sub(r'\b(?:2d|3d) (?=position|location|scale|rotation)', '', t)
    t = re.sub(r'\b(up|down|left|right)wards?\b', r'\1', t)
    t = re.sub(r'^spin (.+?) to ', r'rotate \1 to ', t)
    t = re.sub(r'^(?:put|drop|bring) (?:in|down) ', 'place ', t)
    t = re.sub(r'^(?:bump|turn|crank) up ', 'increase ', t)
    t = re.sub(r'^(?:turn|dial) down ', 'decrease ', t)
    t = re.sub(r'^(create|make|add|place|spawn) (?:an? )?(?:new )?(?:3d |actor of class )', r'\1 ', t)
    t = re.sub(r'\bso (?:it|that it) (says|reads|displays|shows) ', lambda m: 'to ' + m[1][:-1] + ' ', t)
    if which == 'godot':
        t = re.sub(r'^(?:rotate|turn) (.+?) (?:to |at )?(\d+(?: point \d+)?)(?: degrees)?$', r'set \1 rotation to \2', t)
        if m := re.fullmatch(r'(?:add|create|make|place|spawn) (?:an? )?(?:new )?(?:2d |3d )?(label|button|timer|sprite|camera|point light|particle system|particles) (?:named|called) (.+)', t):
            if name := label(m[2]):
                return dict(op='add', kind=m[1], name=name)
        t = re.sub(r'^set (.+?) timer to ', r'set \1 wait time to ', t)
        t = re.sub(r'^make (.+?) auto ?start$', r'enable autostart on \1', t)
        if m := re.fullmatch(r'(?:instantiate|instance|spawn|place|add|insert|drop|put) (?:an? |the )?(?:instance of (?:the )?)?(?:(.+?) scene|scene (?:called |named )?(.+?))(?: (?:as|called|named) (.+?))?(?: (?:in|into|to) (?:the |this )?(?:current |open )?(?:level|scene))?', t):
            if (name := label(m[1] or m[2])) and (not m[3] or label(m[3])):
                return dict(op='spawn', name=name, other=label(m[3] or ''))
    t = re.sub(r'^(?:slide|scoot|push) ', 'move ', t)
    t = re.sub(r'\b(?:world |absolute )?(?:coordinates|position) (?:of |at )?(?=[xyz\d])', '', t)
    t = re.sub(r' (?:in )?(?:and )?(?:name|call) (?:it|that|this) ', ' named ', t)
    t = re.sub(r' to the (left|right)(?=$| by )', r' \1', t)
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
    if m := full(rf'(?:instantiate|spawn|place|add|drop|insert|put|bring) (?:an? |the )?(?:(?:instance|copy) of (?:the )?)?(?:(?:actor )?{asset} (?:called |named )?(.+?)|(.+?) (?:actor )?{asset}(?: actor)?)(?: (?:called|named|as) (.+?))?(?: (?:into|in|to) (?:the |this )?(?:current )?(?:scene|level))?'):
        if (name := label(m[1] or m[2])) and (not m[3] or label(m[3])):
            return dict(op='spawn', name=name, other=label(m[3] or ''))
    if m := full(r'rename (.+?) (?:to|as) (.+)|(?:rename|call|name) (it|this|that) (.+)'):
        if (name := label(m[1] or m[3], True)) and (other := label(m[2] or m[4])):
            return dict(op='rename', name=name, other=other)
    if action := edit(t, which):
        return action
    if m := full(r'(?:select|pick|highlight|grab) (.+?)(?: in the hierarchy)?'):
        if m[1] != 'all' and (name := label(m[1], True)):
            return dict(op='select', name=name)
    if unity and (m := full(rf'(?:attach|add|put|give) (?:an? |the )?({PARTS})(?: component)? (?:to|on|onto) (.+)|give (.+?) (?:an? )?({PARTS})(?: component)?|add (.+?) an? ({PARTS})(?: component)?')):
        if name := label(m[2] or m[3] or m[5], True):
            return dict(op='component', name=name, kind=(m[1] or m[4] or m[6]).replace(' ', ''))
    kinds = SHAPES + r'|(?:empty )?(?:game ?object|object)|empty|camera|(?:point )?light|particle ?system' if unity else r'point ?light|spot ?light|camera(?: actor)?|player ?start|static ?mesh(?: actor)?|target ?point|text ?render'
    if m := full(rf'(?:add|create|make|spawn|place|put|drop in|drop) (?:me )?(?:an? |the )?(?:new )?({kinds})(?: (?:in|into|to) the (?:scene|level|hierarchy))?(?: (?:called|named|(?:and )?(?:call|name) it|with the name) (.+?))?(?: (?:in|to|into) (?:the |this )?(?:scene|level|hierarchy))?'):
        kind = re.sub('.*object$|^empty$', 'empty', m[1]).removesuffix(' actor').replace(' ', '')
        if not m[2] or label(m[2]):
            return dict(op='add', name=label(m[2] or m[1]), kind=kind)
    if m := full(r'(move|put|place|position|rotate|scale|translate) (.+?) (?:to |at |by |to position |to coordinates )(.+)'):
        value = re.sub('^(?:world )?(?:position|location|coordinates) ', '', m[3])
        if (name := label(m[2], True)) and (xyz := coordinates(value, which)):
            field = {'rotate': 'rotation', 'scale': 'scale'}.get(m[1], 'position')
            if ' by ' in t or m[1] == 'translate':
                if field != 'position':
                    return None
                field = 'offset'
            return dict(op='transform', name=name, field=field, **xyz)
    t = re.sub(r' (?:pixels?|px|centimeters?|cm)\b', ' units', t)
    if m := full(rf'(?:move|shift|nudge|raise|lower|lift|bring|drop) (.+?) (?:by )?(?:(up|down|left|right|forward|back|backwards) (?:by )?({say.NUM})(?: units?)?|({say.NUM})(?: units?)? (up|down|left|right|forward|back|backwards)|({say.NUM}) units?)'):
        way = m[2] or m[5] or ('down' if t.startswith(('lower', 'drop')) else 'up' if t.startswith(('raise', 'lift')) else '')
        n = say.number(m[3] or m[4] or m[6])
        if way and n is not None and 0 < n <= 1000000 and (name := label(m[1], True)):
            if which == 'godot':
                return dict(op='move', name=name, way=way, by=n)
            right, up, forward = ('x', 'y', 'z') if unity else ('y', 'z', 'x')
            axis = right if way in ('right', 'left') else up if way in ('up', 'down') else forward
            xyz = dict(x=0, y=0, z=0)
            xyz[axis] = n if way in ('up', 'right', 'forward') else -n
            return dict(op='transform', name=name, field='offset', **xyz)
    return setting(t, which)


FIELDS = '|'.join(VALUES)
EDITS = {'add', 'spawn', 'rename', 'set', 'transform', 'component', 'material', 'text', 'move'}
VECTOR = {'scale', 'position', 'rotation'}
GAIN = {'big': 'scale', 'large': 'scale', 'fast': 'speed', 'bright': 'intensity', 'heavy': 'mass'}
FACTORS = {'double': 2, 'twice': 2, 'triple': 3, 'halve': .5, 'half': .5}


def relative(t):
    """The helper reads the current value at the time of the edit, not while parsing."""
    t = re.sub(r"['’]s\b", '', t)
    t = re.sub(r' (?:of )?what it is$', '', t)
    t = re.sub(r'^(?:shrink|reduce|cut) (.+?) to half$', r'halve \1', t)
    t = re.sub(r'^knock (.+?) percent off (.+)', r'decrease \2 by \1 percent', t)
    t = re.sub(r'^bump (.+?) up (?:a little|a bit) in size$', r'make \1 a bit bigger', t)
    t = re.sub(r'^bump (.+?) size up (?:a little(?: bit)?|a bit)$', r'make \1 a bit bigger', t)
    t = re.sub(r'^shrink (.+?) to half (?:its |the )?size$', r'halve \1 size', t)
    t = re.sub(r'^take (.+?) down to (?=.+ smaller$)', r'make \1 ', t)
    t = re.sub(r'^knock (.+?) down by ', r'decrease \1 by ', t)
    t = re.sub(r'^slow (.+?)(?: down)? to ', r'make \1 speed ', t)
    t = re.sub(r'^(?:speed up|slow down) (.+?) so (?:that )?it (?:runs|plays|moves) ', r'make \1 ', t)
    t = re.sub(r' (twice|double|half|triple) (?:its |the )?rate$', r' \1 speed', t)
    t = re.sub(r' (power|intensity|energy|brightness) (twice|half|triple) as strong$', r' \1 \2', t)
    t = re.sub(r'^make (.+?) speed (half|double|triple) speed$', r'make \1 speed \2', t)
    t = re.sub(r'^(?:set|change) (.+?) to (?:run|play|move|go|animate) (?:at )?', r'make \1 ', t)
    t = re.sub(r'^bump (.+?) up to ', r'make \1 ', t)
    t = re.sub(r'^(.+?) should (run|play|move|go|animate) ', r'make \1 \2 ', t)
    t = re.sub(r'^(?:make|have|let) (.+?) (?:run|play|move|go|animate) (?:at )?', r'make \1 ', t)
    t = re.sub(r'^(?:run|play) (.+?) at ', r'make \1 ', t)
    t = re.sub(r'^(?:give|set|make|scale) (.+?) (?:to )?(double|twice|half|triple) (?:its |the )?(?:current |normal )?(' + FIELDS + r')$', r'make \1 \3 \2', t)
    if m := re.search(r'(?:times|\dx|twice|triple) (?:as )?(bigger|larger|faster|brighter)$', t):
        t = t[:m.start(1)] + {'bigger': 'big', 'larger': 'large', 'faster': 'fast', 'brighter': 'bright'}[m[1]]
    t = re.sub(r' by (?:a |one )(quarter|fifth|half)$', lambda m: ' by ' + {'quarter':'25', 'fifth':'20', 'half':'50'}[m[1]] + ' percent', t)
    t = re.sub(r'^(grow|enlarge|shrink) (.+?) (?:a bit|a little|slightly)$', lambda m: 'make ' + m[2] + (' smaller' if m[1] == 'shrink' else ' bigger'), t)
    t = re.sub(r'^(dim|brighten) (.+?) by ', lambda m: ('decrease ' if m[1] == 'dim' else 'increase ') + m[2] + ' brightness by ', t)
    t = re.sub(rf'^give (.+?) ({say.NUM}) more ({FIELDS})$', r'increase \1 \3 by \2', t)
    t = re.sub(rf'^add ({say.NUM})(?: units?)? to (.+)$', r'increase \2 by \1', t)
    t = re.sub(r'^(?:grow|enlarge) ', 'scale up ', t)
    t = re.sub(r'^shrink ', 'scale down ', t)
    t = re.sub(r'^(?:cut|reduce) (.+?) in half$', r'halve \1', t)
    t = re.sub(r'^(?:scale|size) (up|down) (.+?) by ', r'scale \2 \1 by ', t)
    t = re.sub(r'^make (.+?) (?:twice|double) (?:its |the |as much )?(?:current )?size$', r'double \1 size', t)
    t = re.sub(r'^make (.+?) half (?:its |the )?(?:current )?size$', r'halve \1 size', t)
    t = re.sub(r'\b(?:particle ?system|particle effect|particles) (?:on|for) ', '', t)
    t = re.sub(r' (?:to )?(?:2 ?x|two times|twice)(?: its (?:normal |current )?(?:size|speed))?$', ' twice', t)
    t = re.sub(r'^(?:speed up|slow down) (.+?) (?:by |to )?(twice|double|half|triple)(?: speed)?$', r'make \1 speed \2', t)
    t = re.sub(r'^turn (.+?) (up|down) by ', lambda m: ('increase ' if m[2] == 'up' else 'decrease ') + m[1] + ' by ', t)
    t = re.sub(r'^((?:decrease|reduce|cut|shrink) .+) by half$', r'\1 by 50 percent', t)
    if m := re.fullmatch(rf'(?:make|scale|set|reduce|increase) (.+?) (?:to |by )?({say.NUM})(?: times| ?x) (?:as )?(big|large|bright|fast|heavy)', t):
        field = GAIN[m[3]]
        name, _ = subject(m[1] + ' ' + field)
        factor = say.number(m[2])
        if factor is None:
            return
    elif m := re.fullmatch(r'multiply (.+?) by (.+)', t):
        name, field = subject(m[1])
        factor = say.number(m[2])
        if not field or factor is None:
            return
    elif m := re.fullmatch(r'(double|halve|triple) (.+?)(?: by scaling it)?', t):
        name, field = subject(m[2])
        if not field:
            name, field = label(m[2], True), 'scale'
        factor = FACTORS[m[1]]
    elif m := re.fullmatch(r'(?:make|set|scale|turn|bump|reduce|increase|speed up|slow down) (.+?) (?:to |by |up |down )?(twice|half|double|triple)(?: (?:as )?(big|large|bright|fast|heavy|speed|size|brightness))?', t):
        name, field = subject(m[1])
        if not field:
            field = GAIN.get(m[3]) or VALUES.get(m[3]) or 'scale'
            name, _ = subject(m[1] + ' ' + field)
        factor = FACTORS[m[2]]
    elif m := re.fullmatch(rf'(?:make|get|scale) (.+?) (?:just )?(?:(?:a (?:little |tiny )?(?:bit|little|tad|touch)|slightly|somewhat) |({say.NUM}) percent )?(bigger|larger|smaller|faster|slower|brighter|dimmer)(?: just slightly)?', t):
        field = 'scale'
        if m[3] in ('faster', 'slower'):
            field = 'speed'
        elif m[3] in ('brighter', 'dimmer'):
            field = 'intensity'
        name, _ = subject(m[1] + ' ' + field)
        down = m[3] in ('smaller', 'dimmer', 'slower')
        amount = say.number(m[2]) if m[2] else 20 if down else 25
        if amount is None:
            return
        factor = 1 + (-amount if down else amount) / 100
    elif m := re.fullmatch(rf'(?:scale|resize) (.+?)(?: (up|down))? (?:by |to )?({say.NUM}) (percent|times)', t):
        name, field = label(m[1], True), 'scale'
        n = say.number(m[3])
        if n is None:
            return
        factor = n if m[4] == 'times' else (0 if ' to ' in t else 1) + (-n if m[2] == 'down' else n) / 100
    elif m := re.fullmatch(rf'(raise|increase|bump|boost|lower|reduce|decrease|drop|cut) (.+?)(?: up| down)? (?:by )?({say.NUM})(?: percent| units?)?', t):
        name, field = subject(m[2])
        n = say.number(m[3])
        if ' to ' in t or not field or not name or n is None or field in ('position', 'rotation', 'text', 'material', 'autostart', 'gravity', 'kinematic', 'trigger'):
            return
        if m[1] in ('lower', 'reduce', 'decrease', 'drop', 'cut') or ' down ' in t:
            n = -n
        if not t.endswith(' percent'):
            return dict(op='set', name=name, field=field, mode='by', value=n) if field != 'scale' else None
        factor = 1 + n / 100
    else:
        return
    if name and 0 < factor <= 1000000 and field not in ('position', 'rotation', 'material', 'text', 'gravity', 'trigger', 'kinematic', 'autostart'):
        return dict(op='transform' if field == 'scale' else 'set', name=name, field=field, mode='times', value=factor)


def matching(t):
    """Only the named property is copied; 'make these alike' is not a property."""
    t = re.sub(r'^match (.+?) with ', r'match \1 to ', t)
    t = re.sub(r'^transfer (?:a (?:copy|duplicate) of )?', 'copy ', t)
    t = re.sub(rf"^give (.+?'s (?:{FIELDS})) to ", r'copy \1 to ', t)
    t = re.sub(rf"^match (.+?'s (?:{FIELDS})) on ", r'copy \1 to ', t)
    t = re.sub(r'^put (.+?) on the same ', r'give \1 the same ', t)
    t = re.sub(r' equal to (?:that of )?', ' like ', t)
    if m := re.fullmatch(r"(?:move|put|place|position) (.+?) (?:(?:in|at|to) the same (?:place|position|location) as (.+)|where (.+?) is|(?:at|to) (.+?)'s (?:place|position|location))", t):
        dest, field, source = m[1], 'position', m[2] or m[3] or m[4]
    elif m := re.fullmatch(r'(?:resize|scale) (.+?) (?:to )?(?:match|like|the same as) (?:the )?(?:size of |scale of )?(.+)', t):
        dest, field, source = m[1], 'scale', m[2]
    elif m := re.fullmatch(rf'(?:make |have )?(.+?) match (.+?) in ({FIELDS})|match (.+?) to (.+?) in ({FIELDS})', t):
        dest, field, source = m[1] or m[4], VALUES[m[3] or m[6]], m[2] or m[5]
    elif m := re.fullmatch(rf"(?:give|make) (.+?) (?:use )?(.+?)'s ({FIELDS})", t):
        dest, field, source = m[1], VALUES[m[3]], m[2]
    elif m := re.fullmatch(rf'(?:copy|use|apply|take) (?:the )?({FIELDS}) (?:from|of|as) (.+?) (?:over )?(?:to|on|onto|for) (.+)', t):
        field, source, dest = VALUES[m[1]], m[2], m[3]
    elif m := re.fullmatch(rf'(?:give|make|set|let|have) (.+?) (?:have |use |match |to )?(?:the )?(?:same )?({FIELDS}) (?:as|of|like|from|to match) (.+)', t):
        dest, field, source = m[1], VALUES[m[2]], m[3]
    elif m := re.fullmatch(rf'(?:use|apply|give|set) (?:the )?same ({FIELDS}) (?:to|on|for) (.+?) (?:that|as) (.+?)(?: has| uses)?', t):
        field, dest, source = VALUES[m[1]], m[2], m[3]
    elif m := re.fullmatch(rf'(?:use|apply) (?:the )?same ({FIELDS}) as (.+?) (?:on|for|to) (.+)', t):
        field, source, dest = VALUES[m[1]], m[2], m[3]
    elif m := re.fullmatch(rf'(?:copy|apply|use) (.+?)(?:\'s)? ({FIELDS}) (?:over )?(?:to|on|onto|for) (.+)', t):
        source, field, dest = m[1], VALUES[m[2]], m[3]
        if m[0].startswith(('apply ', 'use ')) and field == 'material' and "'s " not in t:
            return
    elif m := re.fullmatch(rf'(?:match|set|change|make|adjust) (.+?) (?:to |with )?(?:match |equal |like |the same as |to be the same as |to )(.+)', t):
        dest, field = subject(m[1])
        source, other = subject(m[2])
        if not field or (other and other != field):
            return
        if not other:
            if not re.search(r'\b(?:match|equal|like|same)\b', t):
                return
            source = label(m[2].removesuffix("'s"), True)
        return copied(dest, field, source)
    elif m := re.fullmatch(r'make (.+?) as (big|large|bright|fast|heavy) as (.+)', t):
        dest, field, source = m[1], GAIN[m[2]], m[3]
    else:
        return
    if EDGE.fullmatch(source):                  # "scale from the left edge" is a place to scale from, and no other object
        return
    name, source = label(dest.removesuffix("'s"), True), label(source.removesuffix("'s"), True)
    return copied(name, field, source)


def copied(name, field, source):
    if name and source:
        op = 'transform' if field in VECTOR else field if field in ('material', 'text') else 'set'
        return dict(op=op, name=name, field=field, source=source)


def binding(t, which):
    context = ''
    t = t.replace('enhanced input', 'input').replace('existing ', '').replace(' within ', ' in ')
    t = re.sub(r'^(?:in|using|under) (?:the )?input (?=(?:bind|map|assign|set|rebind) )', '', t)
    t = re.sub(r'^change ', 'set ', t)
    if m := re.fullmatch(r'(.+?) (?:in|on|for) (?:the )?(?:(?:input )?(?:mapping )?context (.+)|(.+?) (?:input )?(?:mapping )?context)', t):
        t, context = m[1], label(m[2] or m[3])
    if (which == 'unreal') != bool(context):
        return
    t = re.sub(r'^(?:in (?:the )?(?:legacy )?input manager |in (?:the )?input map )| (?:in|on) (?:the )?(?:legacy )?input (?:manager|map)$', '', t)
    t = re.sub(r'^set (?:the )?(?:key|positive button|positive key|binding) (?:for|on|of) ', 'set ', t)
    if m := re.fullmatch(r'(?:bind|rebind|map|assign|set|link|add) (.+?) (?:to|on|as|for) (.+)', t):
        first, second = m.groups()
        if say.key(first) and not say.key(second):
            first, second = second, first
        key = say.key(second)
        if not key or set(key) != {'key'}:
            return
        first = re.sub(r'^(?:a |the )?(?:(?:positive (?:key|button)|key|binding) (?:of|for|on) )?(?:the )?', '', first)
        action = re.sub(r"^(?:input )?(?:action |axis )?|(?:'s)? (?:input |positive )?(?:key|button|action|axis|binding|input)$", '', first)
        name = label(action)
        if name and not say.key(action) and (which == 'godot' or re.fullmatch('[A-Z]|Space|Enter|Tab|Escape', key['key'])):
            return dict(op='key', name=name, other=key['key'], context=context)


def edit(t, which):
    if re.search(r"\b(?:same|copy|transfer|match|like|as|equal|from|where)\b|^(?:use|give|apply|move|put|place|position) .+'s ", t) and (s := matching(t)):
        return s
    if re.match(r'^set (?:.+? )?material(?: (?:on|of|for) .+?)? to ', t):
        return setting(t, which)
    if m := re.fullmatch(r'(?:replace|swap|change) (.+?material|(?:the )?material (?:on|of) .+?) (?:with|for) (.+)', t):
        return setting('set ' + m[1] + ' to ' + m[2], which)
    if m := re.fullmatch(r"(?:apply|assign|use) (.+?) as (.+?)'s material|(?:assign|apply) (.+?) to (.+?) as its material|make (.+?) use (.+?) material", t):
        asset = label(m[1] or m[3] or m[6])
        name = label(m[2] or m[4] or m[5], True)
        if name and asset:
            return dict(op='material', name=name, other=asset)
    if t.startswith('give ') and ' material to ' in t:
        t = 'apply ' + t[5:]
    if m := re.fullmatch(r'(?:apply|use|assign|put|add|set) (?:the )?(?:material (.+?)|(.+?) material) (?:to|on|onto|for) (.+)|give (.+?) (?:the )?(.+?) material', t):
        name, asset = label(m[3] or m[4], True), label(m[1] or m[2] or m[5])
        if name and asset:
            return dict(op='material', name=name, other=asset)
    if m := re.fullmatch(r'(?:make|have|set|change|update) (.+?)(?: to)? (?:say|read|display|show) (.+)', t):
        who, field = subject(m[1])
        name = who if field == 'text' and who != '@' else label(m[1], True)
        if name:
            return dict(op='text', name=name, text=m[2])
    if s := relative(t):
        return s
    if m := re.fullmatch(r'(?:resize|scale) (.+?) (?:to |at )?(?:a )?(?:uniform )?(?:scale (?:of |to )?)?(\d+(?: point \d+)?)', t):
        if not re.search(r'\b(?:to|by|at|x|y|z)\b', m[1]) and (name := label(m[1], True)):
            n = say.number(m[2])
            return dict(op='transform', name=name, field='scale', x=n, y=n, z=n)
    if re.match(r'^(?:bind|rebind|map|assign|link) |\b.*\b(?:input|key|mapping context|positive button)\b', t):
        return binding(t, which)


def clause(t, which):
    # A relative qualifier is not part of the object name. Never drop it
    # from an absolute transform or turn a reference frame into a direction.
    if not re.search(r'\b(?:text|say|read|show|display|caption)\b', t):
        suffix = re.search(r' (?:both )?relative(?: to(?: (?:now|what it is|where it is|(?:its )?(?:current )?(?:value|size|position|spot|location)))?)?(?: now| please)?$', t)
        if suffix:
            s = single(t[:suffix.start()], which)
            if s and (s.get('mode') or s['op'] == 'move' or s.get('field') == 'offset'):
                return [s]
            return
    # "Spawn the prefab as Castle at 2, 3, 4" is creation followed by placement,
    # not an object named CastleAt234.
    if m := re.fullmatch(r'((?:instantiate|spawn|place|create|add|make|put|drop|insert) .+?) (?:at|in|to) (?:world )?(?:position |coordinates )?(.+)', t):
        xyz = coordinates(m[2], which)
        start = re.sub(r'^create (?=.+? (?:prefab|blueprint)\b)', 'place ', m[1])
        if xyz and (first := single(start, which)) and first['op'] in ('add', 'spawn'):
            return [first, dict(op='transform', name='@', field='position', **xyz)]
    if s := single(t, which):
        return [s]


def parse(text, which):
    text = re.sub(r'(?i)\bread/write\b', 'read write', text)
    if len(text) > 360 or any(c in text for c in '/\\;`{}'):
        return
    # Split at actual clauses, not vector coordinates, "one and a half" or "and name it".
    t = say.clear(re.sub(r'(?i)(?:,|\.(?!\d))\s+(?=(?:put|set|move|make|give|double|halve|scale|rotate|apply|add|turn|rename|change|shift|attach)\b)', ' then ', text))
    t = re.sub(r' (?:thanks|thank you)$', '', t)
    t = re.sub(r'\b(?:existing|current) (?=(?:input |mapping |prefab |scene |blueprint |material ))', '', t)
    t = re.sub(r"(?<=s)'(?= )", '', t)
    if which == 'godot':
        t = re.sub(r'\b((?:button|label) (?:called|named) .+?) (?:that (?:says|reads)|with (?:the )?text|saying) ', r'\1 and make it say ', t)
    elif re.search(r'\b(?:move|movement|walk|walking|run|running) speed\b', t):
        return  # Unity and Unreal: speed refers only to particle playback.
    t = re.sub(rf'^(?:take|copy) (?:the )?({FIELDS}) from (.+?) and (?:apply|give|copy) it to ', r'copy \1 from \2 to ', t)
    if t.startswith('give '):
        t = re.sub(rf' and ({NAME} an? (?:{FIELDS}) of )(?=\d)', r' and give \1', t)
    t = re.sub(r' (?:and )?(?:name|call) the (?:instance|actor|object) ', ' named ', t)
    t = re.sub(r' and (?=\d+(?: (?:pixels?|units?|cm))? (?:left|right|up|down|forward|back)\b)', ' then ', t)
    t = re.sub(r'\b(?:x|roll) (-?\d+) (?:y|pitch) (-?\d+) (?:z|yaw) (-?\d+)\b', r'\1 \2 \3', t)
    t = re.sub(r'\bfield of view\b', 'fov', t)
    t = re.sub(rf'\b(?:with|at) (?:an? )?({say.NUM})(?: degrees?)? (fov|intensity|scale)$', r'and set its \2 to \1', t)
    t = re.sub(r'\b(?:with|at) (?:an? )?(fov|intensity|scale) (?:of |set to )?(?=\d)', r'and set its \1 to ', t)
    t = re.sub(r'\b(?:make|create) (?:me )?an? standalone ', 'create a ', t)
    t = re.sub(r'\b(?:set|change|adjust|update) (.+?) to (?:a )?(?:value of )?(\d+(?: point \d+)?) (?:degrees|units)\b', r'set \1 to \2', t)
    t = re.sub(r" (?:and )?(?:call|name) (?:it|that|this) ", ' named ', t)
    t = re.sub(r' (?:in|into) the (?:level|scene) named ', ' named ', t)
    t = re.sub(r' ((?:at|to) (?:position )?(?:minus )?\d+ .+?) named (.+)$', r' named \2 \1', t)
    parts = re.split(r' (?:and then|then|and(?! (?:a half|one half|(?:minus |negative )?(?:\d|x |y |z )))) ', t)
    if len(parts) > 6:
        return
    steps = []
    for part in parts:
        if steps and re.fullmatch(rf'(?:(?:up|down|left|right|forward|back) .+|{say.NUM}(?: (?:pixels?|units?|cm))? (?:up|down|left|right|forward|back))', part):
            part = 'move it ' + part
        if steps and not part.startswith(('set ', 'change ', 'move ', 'rotate ', 'scale ', 'adjust ', 'make ', 'give ')):
            if re.fullmatch(r".+? to (?:minus )?\d+(?: point \d+)?", part) or re.fullmatch(rf"{NAME}(?:'s)? (?:{FIELDS}) \d+(?: point \d+)?", part):
                part = 'set ' + part
        if steps and not re.search(r'\b(?:text|say|read|show|display|caption)\b', part):
            part = part.removesuffix(' too')
        some = clause(part, which)
        if not some:
            return
        steps.extend(some)
    for s in steps:
        if s.get('name', '').startswith('#other:'):
            return
        if s['op'] in ('add', 'spawn', 'rename', 'prefab', 'new'):
            for key in ('name', 'other'):
                if s.get(key) and (m := re.search(r'(?i)\b' + re.escape(s[key]) + r'\b', text)) and not m[0].islower():
                    s[key] = m[0]
        if s['op'] == 'text' and not s.get('source'):
            hits = re.findall(r'(?i)(?<!\w)' + r'\s+'.join(map(re.escape, s['text'].split())) + r'(?!\w)', text)
            if not hits:
                return
            s['text'] = hits[-1]
        if s.get('field') in ('zoom', 'autostart', 'wait_time') and which != 'godot':
            return
        if s.get('field') in ('amount', 'lifetime') and which == 'unreal':
            return
    if len(steps) == 1:
        return steps[0]
    if len(steps) <= 6 and all(s['op'] in EDITS for s in steps):
        return dict(op='batch', steps=steps)


def coordinates(value, which):
    if xyz := vector(value):
        return xyz
    if which == 'godot':
        value = re.sub(r' and y ', ' y ', value)
        if m := say.MOVE_TO.fullmatch('move it to ' + value):
            x, y = say.number(m['x']), say.number(m['y'])
            if x is not None and y is not None:
                return dict(x=x, y=y)


def godot(text):
    """Use the same relative values and descriptions, retaining Godot's Inspector resolver."""
    parsed = parse(text, 'godot')
    if not parsed:
        return
    out = []
    for op in parsed.get('steps', [parsed]):
        act, name = op['op'], op.get('name')
        if act == 'spawn':
            if out:
                return
            out.append(dict(act='add', kind=name, name=op['other'], scene=True))
            continue
        if act == 'add':
            if out or parsed['op'] != 'batch' or op['kind'] not in ('label', 'button', 'timer', 'sprite', 'camera', 'point light', 'particle system', 'particles'):
                return
            out.append(dict(act='add', kind=op['kind'], name=name))
            continue
        if act == 'key':
            return [dict(act='key', name=name, keys=[dict(key=op['other'])], existing=True)]
        if act not in ('transform', 'move', 'material', 'text', 'set'):
            return
        if name == '@':
            name = 'it'
        if act == 'move':
            out.append(dict(act='move', of=name, way=op['way'], by=op['by']))
            continue
        field = op.get('field', act)
        if field == 'offset':
            return
        s = dict(act='set', on=name, of='energy' if field == 'intensity' else field)
        if op.get('source'):
            s['source'] = op['source']
        elif act == 'material':
            s['to'] = op['other']
        elif act == 'text':
            s['to'] = op['text']
        elif mode := op.get('mode'):
            s[mode] = op['value']
        elif act == 'transform':
            s['to'] = [op[k] for k in 'xyz' if k in op]
            if field in ('scale', 'zoom') and len(set(s['to'])) == 1 and len(s['to']) == 3:
                s['to'] = op['x']
        elif field == 'autostart':
            s['to'] = bool(op['value'])
        elif field in ('gravity', 'trigger', 'kinematic'):
            return
        else:
            s['to'] = op['value']
        out.append(s)
    return out
