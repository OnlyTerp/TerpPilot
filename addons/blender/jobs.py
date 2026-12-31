"""Whole requests on the selection. Only his words can start one; never planner text."""
import re

from .spoken import COLOR, N, numbers


CORRECTION = r'\b(?:actually|no|instead|rather|scratch that|i mean|make that|wait|sorry|change that|change (?:my|your) mind|correct (?:myself|yourself|that)|on second thought)\b'
QUESTION = re.compile(r"(?i)\b(?:why|what|(?:^|(?:tell me|show me|know|see|ask) )(?:where|which)|where (?:is|are|do|does|did|can|should)|which (?:one|of)|how (?!about)|should (?:i|we)|would i|can i|could i|"
                      r"is it|are there|will it|explain|tell me|show me how)\b|^\s*when\b")


def reserved(order):
    """A failed selection job can't turn into a new prop, or a partial edit from the planner."""
    return order and (QUESTION.search(order) or re.search(
        r'(?i)\b(?:selected|selection|prefix|(?<!rectangular )(?<!round )(?<!thick )(?<!thin )frames|frame (?:rate|\d+)|longer|lengthen|versions?|variants?|per ?cent|'
        r'collision|colliders?|lods?|atlas|triangle (?:ceiling|limit|budget)|active reference|'
        r'(?:pivot|origin).*(?:height|tall)|(?:height|tall).*(?:pivot|origin)|'
        r'(?:under|below|less than|fewer than) [\d,]+ ?k? (?:tris|triangles))\b', order))


def last(text, pattern):
    found = list(re.finditer(pattern, text))
    if found and all(re.search(CORRECTION, text[a.end():b.start()]) for a, b in zip(found, found[1:])):
        return found[-1][1]


def palette(text):
    # A correction replaces a single identified color, never an arbitrary slot.
    swap = re.search(rf'\b(?:swap|replace|change) (?:(?:that|the) )?({COLOR}) (?:out )?(?:for|with|to) (?:an? )?({COLOR})\b', text)
    if not swap:
        swap = re.search(rf'\b(?:about|for) (?:the )?({COLOR}) (?:file|one|version)[, ]+(?:and )?(?:replace|change|swap) it (?:with|to|for) ({COLOR})\b', text)
    if swap:
        text = text[:swap.start()] + text[swap.end():]
    if re.search(r'\b(?:swap|replace|change it)\b', text):
        return
    colors = re.findall(rf'\b(?:{COLOR})\b', text)
    if swap:
        if swap[1] not in colors:
            return
        colors[colors.index(swap[1])] = swap[2]
    if len(set(colors)) == len(colors) == 3:
        return colors


def ceiling(text):
    if not re.search(r'\b(?:tris|triangles?|triangle count)\b', text):
        return
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    values = list(re.finditer(r'\b(\d+) *(k)?\b', text))
    if not values or re.search(r'\d[.]\d|-\d', text):
        return
    start = 0
    for match in values:
        words = text[start:match.start()]
        bound = re.search(r'\b(?:under|below|fewer than|less than|(?:ceiling|limit|budget|cap)(?: of| to| at)?) *$', words)
        correction = re.search(CORRECTION, words) or re.search(r'\b(?:lower|raise|change|drop|reduce|tighten) (?:(?:that|the) (?:ceiling|limit|budget|cap)|it (?:further )?to)\b', words)
        if not (correction if start else bound):
            return
        start = match.end()
    return int(match[1]) * (1000 if match[2] else 1)


def game_job(t):
    """Only the current selection. A compound request must not fall through to a partial job."""
    if re.search(r'\b(?:godot|roblox|export\w*|glbs?|render|animat\w*|duplicate|delete|rotate|rename|send|instead of|texture maps?)\b', t):
        return
    if not re.search(r'\b(?:selected|selection|picked|this|these)\b', t) or re.search(r'\b(?:not|avoid|instead|never|whether|consider|thinking|suggest|example|want to know)\b', t):
        return
    def scene(task, **args):
        if task in ('size', 'atlas'):
            target = re.search(r'\bselected ([a-z]+)\b', t)
            if target and target[1] not in ('object', 'mesh', 'item', 'model', 'prop', 'asset', 'one', 'and', 'for'):
                args['target'] = target[1]
        return dict(action='scene', task=task, **args)

    kinds = [kind for kind, pattern in (
        ('hull', r'collision|colliders?'),
        ('lod', r'lods?|levels? of detail'),
        ('atlas', r'atlas|texture sheet'),
        ('match', r'reference|active (?:object|mesh)'),
        ('size', r'pivot|origin'),
    ) if re.search(rf'\b(?:{pattern})\b', t)]
    if len(kinds) != 1 or re.search(r'\b(?:tris|triangles?|decimate|paint|recolou?r|offset|margin|padding|apply (?:the )?modifiers?)\b', t):
        return
    nums = re.findall(N, t)
    if kinds == ['hull'] and not nums:
        box = bool(re.search(r'\bbox\b', t))
        hull = bool(re.search(r'\bconvex[ -]hull\b', t))
        if box != hull and re.search(r'\b(?:make|create|build|add|generate|give|put|need)\b', t) and not re.search(r'\b(?:each|per|individual|multiple|oriented|hulls|boxes|capsule)\b', t):
            return scene('collision', shape='box' if box else 'hull')
    if kinds == ['lod'] and nums == ['2'] and re.search(r'\b2 (?!of\b)', t) and re.search(r'\b(?:make|build|generate|give|create|add|i want|i need)\b', t) and re.search(r'\b(?:copies|duplicates|versions|levels|lods)\b', t):
        return scene('lod')
    if kinds == ['atlas'] and (nums == ['1'] or not nums and 'single' in t) and re.search(r'\b(?:bake|needs? baking|want\b[^.?!]*\bbaked)\b', t) and re.search(r'\b(?:base[ -]colou?r|albedo)\b', t):
        if not re.search(r'\b(?:normals?|roughness|metallic|alpha|opacity|ao|emission|light)\b', t):
            return scene('atlas')
    if kinds == ['match'] and re.search(r'\bactive\b', t) and re.search(r'\bmaterial\b', t) and re.search(r'\b(?:match|like|copy|use|give)\b', t):
        if not re.search(r'\b(?:shape|size|scale|geometry|lighting|textures?|uv|colour|color|onto the active|to the active (?:mesh|object)$)\b', t):
            return scene('match')
    if kinds == ['size'] and len(nums) == 1 and re.search(r'\b(?:bottom|base|feet)\b', t) and re.search(r'\b(?:scale|scaling)\b', t):
        height = re.search(rf'(?<![\w.-])({N})\s*(?:m|met(?:er|re)s?)\b', t)
        if height and .001 <= float(height[1]) <= 10000 and re.search(r'\b(?:height|tall|high)\b', t) and not re.search(r'\b(?:width|length|wide|front|forward|rotation|turn|axis|corner|copy|already|currently|right now)\b', t):
            if re.search(r'\b(?:is|was|measures|stands)\s+(?:at\s+)?$', t[:height.start()]):
                return
            return scene('size', value=float(height[1]))


def series(raw):
    prefix = re.search(r'''(?i)\bprefix\s+(?:(?:of|to|is)\s+)?["']?([a-z][a-z0-9_]{0,23})\b''', raw)
    if prefix and prefix[1].lower() not in ('and', 'then', 'start', 'starting', 'from', 'with', 'followed', 'numbered', 'on', 'for', 'at', 'to', 'set', 'the', 'of', 'as', 'is'):
        return prefix[1]
    before = re.search(r'''(?i)\b([a-z][a-z0-9_]{0,23})["']?\s+prefix\b''', raw)
    if before and before[1].lower() not in ('the', 'a', 'an', 'using', 'with', 'name', 'numbered', 'use'):
        return before[1]


def job(order):
    if not order or len(order) > 500 or '\n' in order:
        return
    raw = ' '.join(order.replace('’', "'").split())
    # Discourse markers are not counts or additional protected objects.
    t = re.sub(r'^quick one\b|\bkeep (?:that|it) in mind\b', '', raw.casefold())
    t = numbers(re.sub(r'\brigged one\b', 'rigged mesh', t))
    if re.search(r'\b(?:script|python|console|run(?! a check\b)|publish|send|upload|overwrite|save|remove|erase|except|excluding|unless|maybe|undo|fbx|obj|but not|rather than|not yet|how (?:do|to|can)|should (?:i|we)|would i|tutorial|explain how)\b|[\\/:]\S', t):
        return
    # Diagnostic questions ("check if ... or ...") can only return a report.
    if re.search(r'\b(?:check|inspect|report|diagnose|scan|look)\b', t) and re.search(r'\b(?:open edges|non.manifold|flipped normals|inverted normals)\b', t):
        if not re.search(r'\b(?:export|render|repair|fix|recalculate|fill|flip|delete)\b', t):
            return dict(action='inspect')
        return
    if re.search(r'\b(?:if|or|run)\b', t):
        return
    if re.search(r'\b(?:black|dark)\b', t) and re.search(r'\b(?:game|engine|unity|godot|roblox)\b', t) and re.search(r'\b(?:why|diagnose|check|tell|explain)\b', t):
        return dict(action='scene', task='diagnose')
    if QUESTION.search(t):
        return
    # Never apply part of a destructive or multi-step topology request.
    # A combined triangle count isn't a request to combine the meshes.
    t = re.sub(r'\b(triangles|tris) combined\b', r'\1', t)
    if re.search(r'\b(?:join|merg|combin|split|separate (?:the|this|my)|dissolv|weld|fus|remesh|subdivid|extrud|bevel)\w*\b', t):
        return
    t = re.sub(r"\b(?:(?:don't|do not|never) delete anything|delete nothing|no deletions?)\b", '', t)
    protected = re.findall(r"\b(?:keep(?:ing)?|leave|leaving|(?:don't|do not|without) (?:touch|chang)\w*) (?:the |my |its |that )?([a-z]+)", t)
    t = re.sub(r"\b(?:don't|do not) (?:touch|change) (?:the )?(?:face|grip|handle|barrels?)\b", '', t)
    if re.search(r'\b(?:collision|colliders?|lods?)\b', t):
        t = re.sub(r"\b(?:don't|do not) (?:touch|change) (?:the )?originals?\b", '', t)
    if re.search(r"\b(?:don't|never|delete|stop|cancel|without changing (?:the )?selection|do not|not (?:to |the )?(?:make|change|rotate|export|animate|render|use|give|move|rename|paint|lengthen))\b", t):
        return
    def scene(task, **fields):
        # Don't silently ignore a second target or a constraint we cannot verify.
        preserved = {'length': ('handle', 'grip'), 'budget': ('face', 'head'),
                     'shared': ('barrels', 'barrel'), 'versions': ('original', 'source')}
        if all(name in preserved.get(task, ()) for name in protected):
            return dict(action='scene', task=task, **fields)
    if game := game_job(t):
        if all(name in ('original', 'originals', 'source', 'reference') for name in protected):
            return game
        return
    if re.search(r'\b(?:collision|colliders?|lods?|atlas|bake|reference)\b', t):
        return
    if re.search(r'\b(?:exports?|exported|exporting|glbs?)\b', t):
        if not re.search(r'\bglbs?\b', t) or not re.search(r'\b(?:exports?|exported|exporting)\b', t) or re.search(r'\b(?:folder|directory|path|resize|height|tall|scale|render|rename|longer)\b', t):
            return
        t = re.sub(rf'\b({COLOR}) 1\b', r'\1 one', t)
        if re.search(r'\b(?:variants?|colou?rs?|colou?red|versions?|copies|files)\b', t) and re.findall(r'\d+', t) == ['3']:
            colors = palette(t)
            if colors:
                return scene('versions', colors=colors)
        if re.search(r'\b(?:animate\w*|swing\w*|open\w*)\b', t) and 'frame' in t:
            axes = re.findall(r'\b(?:local )?([xyz])\b', t)
            angle = rf'({N})\s*(?:degrees?|°)'
            pair = re.search(rf'\bfrom ({N})(?:\s*(?:degrees?|°))? to {angle}', t)
            initial = float(pair[1]) if pair else 0
            degrees = pair[2] if pair else last(t, angle)
            timing = t[:pair.start()] + t[pair.end():] if pair else re.sub(angle, '', t)
            if pair and re.search(angle, timing):
                return
            spans = re.search(r'\bframes?\s*(\d+)\s*(?:to|through|and|[-–]|until|(?:and )?ending (?:on|at))\s*(?:frame )?(\d+)', timing)
            if not spans:
                spans = re.search(r'\bframe\s*(\d+)[^\d]{1,100}?\b(?:end|finish)\w* (?:it )?(?:on|at) frame\s*(\d+)', timing)
            if spans and degrees and len(axes) == 1 and not re.search(r'\d', timing[:spans.start()]):
                start, end = map(int, spans.groups())
                tail = timing[spans.end():]
                if re.search(r'\d', tail):
                    change = re.search(CORRECTION, tail) or re.search(r'\bchange (?:the )?(?:final|end|last) ', tail)
                    fixed = re.search(r'\bframe\s*(?:(?:to|at|is) )?(\d+)', tail)
                    if not (change and fixed and change.end() <= fixed.start() and len(re.findall(r'\d+', tail)) == 1):
                        return
                    end = int(fixed[1])
                if 1 <= start < end <= 1000 and abs(initial) <= 180 and abs(float(degrees)) <= 180 and 0 < abs(float(degrees) - initial) <= 180:
                    part = re.search(r'\b(lid|door|hatch|gate|flap|cover)\b', t)
                    return scene('hinge', axis=axes[0].upper(), initial=initial, value=float(degrees), start=start, end=end,
                                 target=part[1] if part else '')
        return
    if re.search(r'\b(?:evening|sunset|dusk|golden hour)\b', t) and re.search(r'\brender\b', t) and not re.search(r'\b(?:jpeg|jpg|exr|animation|rename|new camera)\b', t):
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
    if (count := ceiling(t)) and 100 <= count <= 200000:
        if re.search(r'\b(?:rig|rigged|armature)\b', t) and re.search(r'\b(?:head|face)\b', t):
            if all(name in ('head', 'face', 'separate', 'rig', 'silhouette', 'outline', 'working', 'its', 'their') for name in protected):
                named = re.search(r'\brigged ([a-z]+) (?:meshes?|set|model|character|pack)\b', t)
                return dict(action='scene', task='budget', limit=count, face=True, rig=True, target=named[1] if named else '')
            return
        return scene('budget', limit=count, face=bool(re.search(r'\b(?:face|head)\b', raw, re.I)))
    if re.search(r'\b(?:origin|pivot)\b', t) and re.search(r'\b(?:feet|bottom|base)\b', t) and re.search(r'\b(?:forward|forwards|front|faces?|turn|rotate)\b', t):
        to_front = re.search(r'(?:\+y|positive y)\b.*\b(?:to|along|toward|towards|down|on|into|point|facing|face|faces|forward)\s+(?:the )?-y\b', t)
        instead = re.search(r'-y\b.*\binstead of (?:\+y|positive(?: y)?)\b', t)
        if (to_front or instead) and not re.search(r'\b(?:x|z|degrees)\b', t):
            return scene('forward')
    if 'selected' not in t and 'selection' not in t:
        return
    if re.search(r'\b(?:names?|rename|renumber|number\w*)\b', t):
        prefix = series(raw)
        if not re.search(r'\b(?:suffix|reverse|alphabetical|sort|start(?:ing)? (?:at|from) (?!1\b))', t):
            if prefix:
                return scene('names', prefix=prefix)
            if 'prefix' not in t and re.search(r'\b(?:tidy|clean up|organize)\b', t) and not re.search(r'\b(?:call|as|to|using|with|number\w*)\b', t):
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
