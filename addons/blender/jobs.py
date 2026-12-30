"""Whole requests on the selection. Only his words can start one; never planner text."""
import re

from .spoken import COLOR, N, numbers


CORRECTION = r'\b(?:actually|no|instead|rather|scratch that|i mean|make that|wait|sorry|change that|on second thought)\b'
QUESTION = re.compile(r"(?i)\b(?:why|what|where|which|how (?!about)|should (?:i|we)|would i|can i|could i|"
                      r"is it|are there|will it|explain|tell me|show me how)\b|^\s*when\b")


def reserved(order):
    """A failed selection job can't turn into a new prop, or a partial edit from the planner."""
    return order and (QUESTION.search(order) or re.search(
        r'(?i)\b(?:selected|selection|prefix|frames?|longer|lengthen|versions?|variants?|per ?cent|'
        r'(?:under|below|less than|fewer than) [\d,]+ ?k? (?:tris|triangles))\b', order))


def last(text, pattern):
    found = list(re.finditer(pattern, text))
    if found and all(re.search(CORRECTION, text[a.end():b.start()]) for a, b in zip(found, found[1:])):
        return found[-1][1]


def palette(text):
    # A correction replaces a single identified color, never an arbitrary slot.
    swap = re.search(rf'\b(?:swap|replace|change) (?:(?:that|the) )?({COLOR}) (?:out )?(?:for|with|to) (?:an? )?({COLOR})\b', text)
    if swap:
        text = text[:swap.start()] + text[swap.end():]
    colors = re.findall(rf'\b(?:{COLOR})\b', text)
    if swap:
        if swap[1] not in colors:
            return
        colors[colors.index(swap[1])] = swap[2]
    if len(set(colors)) == len(colors) == 3:
        return colors


def job(order):
    if not order or len(order) > 500 or '\n' in order:
        return
    raw = ' '.join(order.replace('’', "'").split())
    t = numbers(raw.casefold())
    if re.search(r'\b(?:script|python|console|run|publish|send|upload|overwrite|save|remove|erase|except|excluding|unless|if|maybe|or|undo|fbx|obj|but not|rather than|not yet|how (?:do|to|can)|should (?:i|we)|would i|tutorial|explain how)\b|[\\/:]\S', t):
        return
    if re.search(r'\b(?:black|dark)\b', t) and re.search(r'\b(?:game|engine|unity|godot|roblox)\b', t) and re.search(r'\b(?:why|diagnose|check|tell|explain)\b', t):
        return dict(action='scene', task='diagnose')
    if QUESTION.search(t):
        return
    # Never apply part of a destructive or multi-step topology request.
    if re.search(r'\b(?:join|merg|combin|split|separate (?:the|this|my)|dissolv|weld|fus|remesh|subdivid|extrud|bevel)\w*\b', t):
        return
    t = re.sub(r"\b(?:(?:don't|do not|never) delete anything|delete nothing|no deletions?)\b", '', t)
    protected = re.findall(r"\b(?:keep(?:ing)?|leave|leaving|(?:don't|do not|without) (?:touch|chang)\w*) (?:the |my |its )?([a-z]+)", t)
    t = re.sub(r"\b(?:don't|do not) (?:touch|change) (?:the )?(?:face|grip|handle|barrels?)\b", '', t)
    if re.search(r"\b(?:don't|never|delete|stop|cancel|without changing (?:the )?selection|do not|not (?:to |the )?(?:make|change|rotate|export|animate|render|use|give|move|rename|paint|lengthen))\b", t):
        return
    def scene(task, **fields):
        # Don't silently ignore a second target or a constraint we cannot verify.
        preserved = {'length': ('handle', 'grip'), 'budget': ('face', 'head'),
                     'shared': ('barrels', 'barrel'), 'versions': ('original', 'source')}
        if all(name in preserved.get(task, ()) for name in protected):
            return dict(action='scene', task=task, **fields)
    if re.search(r'\b(?:exports?|exported|exporting|glbs?)\b', t):
        if not re.search(r'\bglbs?\b', t) or not re.search(r'\b(?:exports?|exported|exporting)\b', t) or re.search(r'\b(?:folder|directory|path|resize|height|tall|scale|render|rename|longer)\b', t):
            return
        if re.search(r'\b(?:variants?|colou?rs?|versions?|copies)\b', t) and re.search(r'\b3\b', t):
            colors = palette(t)
            if colors:
                return scene('versions', colors=colors)
        if re.search(r'\b(?:animate\w*|swing\w*|open\w*)\b', t) and 'frame' in t:
            axes = re.findall(r'\b(?:local )?([xyz])\b', t)
            angle = rf'({N})\s*(?:degrees?|°)'
            degrees = last(t, angle)
            timing = re.sub(angle, '', t)
            spans = re.search(r'\bframes?\s*(\d+)\s*(?:to|through|and|[-–]|until|(?:and )?ending (?:on|at))\s*(?:frame )?(\d+)', timing)
            if not spans:
                spans = re.search(r'\bframe\s*(\d+)[^\d]{1,100}?\b(?:end|finish)\w* (?:it )?(?:on|at) frame\s*(\d+)', timing)
            if spans and degrees and len(axes) == 1:
                start, end = map(int, spans.groups())
                tail = timing[spans.end():]
                if re.search(r'\d', tail):
                    change = re.search(CORRECTION, tail)
                    fixed = re.search(r'\bframe\s*(?:(?:to|at|is) )?(\d+)', tail)
                    if not (change and fixed and change.end() <= fixed.start() and len(re.findall(r'\d+', tail)) == 1):
                        return
                    end = int(fixed[1])
                if 1 <= start < end <= 1000 and 0 < abs(float(degrees)) <= 180:
                    part = re.search(r'\b(lid|door|hatch|gate|flap|cover)\b', t)
                    return scene('hinge', axis=axes[0].upper(), value=float(degrees), start=start, end=end,
                                 target=part[1] if part else '')
        return
    if re.search(r'\b(?:evening|sunset|dusk|golden hour)\b', t) and re.search(r'\brender\b', t):
        return scene('evening')
    if re.search(r'\b(?:render|animate|duplicate|copy|add|rotate|turn)\b', t) and not re.search(r'\b(?:origin|pivot)\b', t):
        return
    if re.search(r'\b(?:lengthen|longer|extend|stretch)\b', t) and re.search(r'\b(?:sword|blade|shaft|selected|this)\b', t):
        pct = last(t, rf'({N})\s*(?:%|percent)')
        if pct and 0 < float(pct) <= 200 and not re.search(r'\b(?:tip|middle|center|both ends|shorter|width|wider)\b', t):
            part = re.search(r'\b(blade|shaft|plank|pole|beam|barrel|bar|rod)\b', t)
            target = part[1] if part else 'blade' if 'sword' in t else ''
            if target or not protected and not re.search(r'\b(?:keep|leave|without|unchanged|alone)\b', t):
                return scene('length', value=float(pct), target=target)
    if re.search(r'\b(?:tris|triangles)\b', t) and re.search(r'\b(?:under|below|fewer than|less than)\b', t):
        text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
        limit = last(text, r'\b(?:under|below|fewer than|less than) (\d+ ?k?)\b')
        if len(re.findall(r'\d+', text)) != len(re.findall(r'\b(?:under|below|fewer than|less than) \d+', text)):
            return
        if limit and 100 <= (count := int(limit.replace(' ', '').replace('k', '000'))) <= 200000:
            return scene('budget', limit=count, face=bool(re.search(r'\b(?:face|head)\b', raw, re.I)))
    if re.search(r'\b(?:origin|pivot)\b', t) and re.search(r'\b(?:feet|bottom|base)\b', t) and re.search(r'\b(?:forward|forwards|front|faces?|turn|rotate)\b', t):
        to_front = re.search(r'(?:\+y|positive y)\b.*\b(?:to|along|toward|towards|down|on|into|point|facing|face|faces|forward)\s+(?:the )?-y\b', t)
        instead = re.search(r'-y\b.*\binstead of (?:\+y|positive(?: y)?)\b', t)
        if (to_front or instead) and not re.search(r'\b(?:x|z|degrees)\b', t):
            return scene('forward')
    if 'selected' not in t and 'selection' not in t:
        return
    if re.search(r'\b(?:names?|rename|renumber|number\w*)\b', t):
        prefix = re.search(r'''(?i)\bprefix\s+(?:(?:of|to)\s+)?["']?([a-z][a-z0-9_]{0,23})\b''', raw)
        if not re.search(r'\b(?:suffix|reverse|alphabetical|sort|starting (?:at|from) (?!1\b))', t):
            if prefix:
                return scene('names', prefix=prefix[1])
            if 'prefix' not in t and re.search(r'\b(?:tidy|clean up|organize)\b', t):
                return scene('names', prefix='Prop')
    if re.search(r'\b(?:same|share\w*|all|every|matching)\b', t):
        if re.search(r'\b(?:brushed|rusty|rusted|polished|scratched|engraved|tarnished|oxidized)\b', t):
            return  # plain metal isn't a textured finish
        wanted = re.search(r'\bselected (?:set of )?([a-z]+)\b', t)
        noun = wanted[1] if wanted and wanted[1] not in ('meshes', 'objects', 'props', 'items', 'ones', 'set') else ''
        colors = re.findall(rf'\b(?:{COLOR})\b', t)
        if protected and (not noun or noun in ('barrel', 'barrels')):
            return
        if not colors and re.search(r'\b(?:worn|weathered|aged) (?:wood|wooden|timber)\b', t):
            return scene('shared', target=noun, color='brown', finish='wood')
        if len(colors) == 1 and (finish := re.search(r'\b(metallic|metal|matte|glossy)\b', t)):
            return scene('shared', target=noun, color=colors[0], finish=finish[1])
