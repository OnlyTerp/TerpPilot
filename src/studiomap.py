"""One reviewed edit to an existing local map. No generated code or downloaded assets."""
import json
import re
import uuid

import pc
import privacy
import reflex
import studiolive
import studioplace
import undo
from outcome import Outcome


CORRECTION = re.compile(r"\b(?:actually|scratch that|wait|no|sorry|i meant|instead go with|change (?:it|that) to|make (?:it|that)|on second thought|rather than that)\b")
LAMP = r'(?:street[ -]?)?(?:lamp(?:[ -]?post)?|light)s?'
STYLE_EXCLUSIONS = r'behaviou?rs?|actions?|callbacks?|events?|logic|interactions?|animations?|hover|clicks?|captions?|labels?|wording|text|positions?|layout|sizes?'
ASK = 'I left the map alone. Which single target and final change should I use?'


def settings(op, text, numbers):
    """Bind each requested value to one supported field. Never discard leftover quantities."""
    rest = text
    args = {}
    if op == 'night':
        for name, field, limit in (('clock', 'clock ?time', 24), ('brightness', 'brightness', 10)):
            value = re.search(rf'\b{field}\s*(?:(?:to|at|of|is|=|:)\s*)?(\d{{1,2}}(?:\.\d{{1,3}})?|\.\d{{1,3}})\b', rest)
            if value:
                args[name] = float(value[1])
                if args[name] > limit or name == 'clock' and args[name] == 24:
                    return
                rest = rest[:value.start()] + rest[value.end():]
        if re.search(r'\b(?:brightness|clock ?time|time of day|ambient|fog|skybox|sunset|hue|tint|pm|am|red|green|purple|orange|blue|white|black)\b', rest):
            return
        args.setdefault('clock', 0)
        args.setdefault('brightness', 1)
    elif op == 'fit':
        hit = re.search(r'\b(?:buttons?|tap targets?) (?:to be |at |exactly |at least |are |be |to )*(\d{2})[ -]*(?:pixels?|px|points?) (?:tall|high)\b', rest)
        if hit:
            args['height'] = int(hit[1])
            if not 44 <= args['height'] <= 80:
                return
            rest = rest[:hit.start()] + rest[hit.end():]
            rest = re.sub(rf'\b(?:use|keep (?:it|them) at) {args["height"]}(?: (?:pixels?|px|points?))?(?=[,.!?]|$)', '', rest)
    rest = re.sub(r'\b(?:this one|that one|selected one|the one|one selected|one row|one building|one step|one undo|one button|each one|every one|old one|new one)\b', '', rest)
    if numbers.search(rest) or re.search(r'\d|%|#|\b(?:half|quarter|double|triple|twice|percent|dozen|hundred|thousand)\b', rest):
        return
    return args


def request(text, numbers):
    """Keep map jobs distinct from scripts, selection shortcuts and new game wishes."""
    def has(pattern):
        return re.search(rf'\b(?:{pattern})\b', text)

    if has('publish|upload|send|save|discord|codex|claude|remind|email|chat|cancel|never mind|ignore previous|wishlist|to my list|transcript|tutorial|spotify|youtube|list of tasks'):
        return
    if has('creator store|toolbox|free models?'):
        if has('buy|purchase|spend|robux|pay'):
            return studiolive.question('I won’t purchase or insert anything. Which listing and price do you want to review yourself?')
        if has('scan|inspect|check|insert|use|run|add|import|script'):
            return dict(act='job', kind='map', op='scan')
    if has('map|place|world') and has(r'lag\w*|stutter\w*|chug\w*|slow\w*|frame drops?|fps|hitch\w*|performance') and has('why|what|where|find|check|diagnose|investigate|evidence|look|tell|figure|cause|counts?|numbers|how many'):
        if has('(?:micro ?)?profiler|frame time|timings?'):
            return studiolive.question("I can't read the live MicroProfiler. Counts won't tell us frame time. Which profiler labels and timings can you share?")
        return dict(act='job', kind='map', op='lag', counts=bool(has('counts?|how many|numbers')))
    # Descriptions of the setting are not quantities, targets or corrections.
    # Retain imperatives and restrictions, including quantities after "on".
    text = re.sub(r"\b(?:the |this |our )?(?:city|map|place|town|building)(?: has| with|(?:'s| is) (?:pretty |really )?(?:dense|packed|busy) with) (?:two|three|four|\d+) (?:floors|levels|stories|storeys)\b", '', text)
    text = re.sub(r'\b(?:two|three|four|\d+)[ -](?:floor|story|storey|level) (?=city|town|map|building)', '', text)
    ops = {
        'lamps': has(LAMP) and has('road|street|avenue|path'),
        'trees': has(r'old[ _-]?[a-z]+') and has(r'new[ _-]?[a-z]+') and has(r'swap\w*|replac\w*|switch\w*|substitute|trade|convert'),
        'sign': has(r'\w*sign') and has('spawn') and has(r'bigger|larger|read\w*|legible|scale|size|visible'),
        'guide': has(r'arrows?|wayfinding|lead|guide|directions?|show.*way') and has(r'spawn|players?|find|way|lost|nobody'),
        'fit': has(r'mobile|phones?|iphone\w*|small screens?') and has(r'\w*(?:window|panel|frame|menu|dialog)|shop ui') and has(r'fit\w*|cut(?:ting)? off|off[ -]?screen|wide|overfl\w*|clip\w*|spill\w*|cramp\w*|resize|scal\w*|too big|responsive|unreachable|tiny'),
        'style': has('buttons?|textbuttons?') and has('selected|selection|this one|this button|highlighted') and has(r'styl\w*|match\w*|look|same|copy|like|consistent'),
        'clean': has(r'below|underneath|under|beneath') and has('map|world|baseplate') and has('parts|debris|pieces|junk|blocks'),
        'anchor': has('anchor|anchoring|be anchored|set everything to anchored') and has('unanchored|loose|everything|all|every|whole|entire'),
        'night': has(r'night(?:time)?|midnight') and has('lighting|map|world|place|version|scene'),
    }
    matches = [key for key, value in ops.items() if value]
    if not matches:
        return
    if matches == ['guide'] and has('put|add|lay|place|create|drop'):
        text = re.sub(r"\b(?:don't know|do not know|can.t figure out|cannot figure out) how to (?=get to|reach|find)", 'lost near ', text)
    if len(matches) != 1 or has(r'what if|how (?:to|do|can|would|should)|could i|should i|would it|is it possible|explain|preview|dry run|read.only|without changing anything|just (?:look|tell)|before you|unless|maybe|either|except|exclude|only if|scripts?|code|prices?|coins?|rewards? for|publish|rojo|shared package'):
        return studiolive.question(ASK)
    op = matches[0]
    args = {} if op == 'lamps' else settings(op, text, numbers)
    if args is None:
        return studiolive.question('I left the map alone. Which exact settings and units should I use?')
    # Constraints about future undo or avoiding overlap aren't negative
    # instructions about which objects to change.
    if op == 'night':
        if has(r'visib\w*|see|readable|legible|contrast|stand out|recogniz\w*'):
            return studiolive.question("I can't verify visibility in Play. Should I change Lighting only?")
        text = re.sub(r'\b(undo|undoable|revert)\b[^.;!?]{0,40}\bif (?:it looks bad|i hate it|i don.t like it|the team hates it)(?=[.!?]|$)', r'\1', text)
        text = re.sub(r"\b(?:leave|do not touch|don't touch) (?:the )?(?:(?:roads?|bridges?|buildings?|terrain|map|world|and|all|the) )*(?:geometry|roads?|buildings?|bridge|terrain)(?: alone| unchanged)?(?=[,.!?]|$)", '', text)
    if op == 'trees':
        text = re.sub(r"\b(?:don't|do not) (?:move|rotate) (?:them|any of them)\b", '', text)
    if op == 'clean':
        text = re.sub(r"\b(?:the )?(?:underground )?basement (?:is|was) (?:supposed|meant) to be there,? (?:so )?(?:leave|keep) (?:that|it) alone\b", 'keep the basement', text)
    if op == 'style':
        # Strip only explicit preservation clauses, not requests to copy
        # additional properties or wire up another button's behavior.
        fields = rf'(?:(?:their|the|its|all|every|each|original|and|or|{STYLE_EXCLUSIONS})\b[, ]*)+'
        rest = re.sub(rf"\b(?:keep|leave|don't (?:change|touch)|do not (?:change|touch)|without changing) {fields}", '', text)
        if re.search(rf'\b(?:{STYLE_EXCLUSIONS}|function\w*|do the same|work like)\b', rest):
            return studiolive.question('Should I match only the visual style, leaving behavior, captions and layout unchanged?')
    if op == 'fit':
        text = re.sub(r"\b(?:don't|do not) let (?:them|anything|the buttons) overlap\b", '', text)
        text = re.sub(r'\bno other value(?=[.!?]|$)', '', text)
    if op == 'lamps':
        text = re.sub(r"\bi was going to (?:say|ask for)\b(?=[^.;!?]*\b(?:actually|no|instead|wait)\b)", '', text)
    if op == 'guide':
        text = re.sub(r"\bno (?:clue|idea)\b|\bactually (?=lead|show|help|guide|find)", '', text)
    if op == 'sign':
        if has(r'(?:only|just) (?:the )?size|size only|keep .*colou?rs?'):
            return studiolive.question('May I also adjust the label contrast for readability?')
        text = re.sub(r'\bmake it (?=(?:bigger|larger|readable|legible)\b)', 'make ', text)
    last = CORRECTION.split(text)[-1]
    if (re.match(r"^(?:hey[, ]+)?(?:what|why|when|where|how|would i|can i|can we|is|does|do i|should|stop|never|don't|do not)\b", text)
            or has(r'if|would happen|could happen|are you able|before doing|could we|tell me|show me how|asks?|says?|said to|instead of (?:doing|making)|skip|apart from|excluding|but not|no changes|do nothing|hold off|stop|forget it|don.t do|leave it|never mind|not yet|only (?:preview|inspect)|without (?:editing|modifying)')):
        return studiolive.question(ASK)
    if has(r'and (?:then )?(?:publish|buy|rename|rotate|paint|recolor|destroy|add a script|teleport|play|test|run)|until|only (?:change|edit|remove|delete|move|anchor|apply|style|replace)|draft|proposal|simulate|hypothetical|would you recommend'):
        return studiolive.question(ASK)
    if re.search(r"\b(?:don't|do not|never|not|avoid|without|leave|keep)\b[^.;!?]*\b(?:anchor|swap|replace|make|change|touch|edit|move|delete|remove|add|put|place|style|resize|create|use|fix|any(?:thing)?|alone)\b", text):
        # Only accept explicit preservation of fields outside the operation.
        safe = {'style':rf'{STYLE_EXCLUSIONS}|move', 'sign':r'text|wording|words|message',
                'trees':r'locations?|positions?|rotation|orientation|facing|pivot|cframe', 'clean':r'basement|underground'}
        for clause in re.findall(r"\b(?:don't|do not|never|not|avoid|without|leave|keep)\b[^.;!?]*",text):
            if op == 'clean' and has('basement') and re.fullmatch(r"(?:don't|do not) touch (?:that|it)", clause):
                continue
            if op not in safe or not re.search(rf'\b(?:{safe[op]})\b',clause) or re.search(r'\b(?:except|buttons?|sign|swap|replace|remove|delete|style)\b',clause):
                return studiolive.question(ASK)
    if not has(r'put|drop|place|line|add|set|give|lay|spread|plant|install|space|arrange|build|create|make|fix|fit|rework|scale|enlarge|resize|clean|clear|remove|sweep|delete|toss|purge|get rid|anchor|match|copy|style|restyle|lead|show|guide|swap\w*|replac\w*|switch\w*|turn|need\w*|want|doesn\'t fit|does not fit'):
        return studiolive.question(ASK)
    if op == 'lamps':
        values = []
        if has(r'studs?|feet|meters?|pixels?|degrees?|percent|brightness|spacing of|red|blue|green') or re.search(r'%|#|[-.]\d', text):
            return studiolive.question(ASK)
        for m in numbers.finditer(text):
            if m[0] == 'one' and re.match(r' (?:end|side|edge|road|row|line|step|go|undo)\b', text[m.end():]):
                continue
            n = int(m[0]) if m[0].isdigit() else reflex.hundreds(m[0].replace('-', ' '))
            if n is None or re.match(r'\s*(?:studs?|feet|meters?|%|per side|each side|on each)', text[m.end():]):
                return studiolive.question(ASK)
            values.append((m.start(), n))
        split = (len(values) == 3 and values[0][1] == values[1][1]*2 == values[2][1]*2
                 and has('total') and re.search(r'\bon (?:the )?left (?:side )?and\b', text[values[1][0]:values[2][0]])
                 and re.search(r'\bon (?:the )?right side\b', text[values[2][0]:]))
        if split:
            values = values[:1]
        both = bool(split or has('both sides|both edges'))
        if (not values or not 1 <= values[-1][1] <= 80 or has('alternate|stagger|or|minus|plus|more|fewer')
                or (not split and has('left|right side'))
                or (has('both|sides|edges') and not both)
                or (both and (values[-1][1] % 2 or has('one side|one edge|single side|not|only one')))
                or any(n != prev and not CORRECTION.search(text[i:j]) for (i,prev),(j,n) in zip(values,values[1:]))
                or re.search(r'\bnot\s*$',text[:values[-1][0]]) or has(r'\d\.\d|per side|each side|on each')):
            return studiolive.question('How many lamps total should go beside the selected road?')
        args.update(count=values[-1][1], both=both)
        road = re.search(r'\b([a-z][a-z0-9_]*) (road|street|avenue|path)\b(?! (?:lamps?|lights?))', text)
        if road and road[1] not in ('this', 'the', 'selected', 'that', 'my', 'our', 'current', 'a', 'each', 'straight', 'long'):
            args['road'] = ''.join(road.groups())
    elif op == 'trees':
        text = re.sub(r'\b(old|new) (?=\1[a-z])', '', text)
        names = [set(re.findall(rf'\b{prefix}[ _-]?([a-z][a-z0-9_]*)\b', text)) - {'one','ones','model','models'} for prefix in ('old','new')]
        if not names[1] and len(names[0]) == 1 and has('new one'):
            names[1] = {next(iter(names[0])).removesuffix('s')}
        for nameset in names:
            if len(nameset) == 2:
                stem = min(nameset, key=len)
                nameset.discard(stem+'s')
        if any(len(s) != 1 for s in names) or not has('all|every|each|across') or not re.search(r'\bold.*\bnew', text):
            return studiolive.question('Which old model and which read-only replacement should I use?')
        old, new = names[0].pop(), names[1].pop()
        if old == new+'s':
            old = new
        args.update(old='old'+old, new='new'+new, pivot=bool(has('pivots?|cframes?')))
    elif op == 'style':
        if not re.search(r'\b(?:all|every|each|across|these|buttons (?:here|in this|on this))\b', last) or has('only the selected|except|aside from|apart from|only in|just in|keep .* colors?|keep .* fonts?'):
            return studiolive.question(ASK)
        local = has(r'this|these|here|current|set|panel|menu|window|frame|screen|list|group|nearby')
        args['panel'] = bool(local or not has(r'startergui|entire (?:game|place)|whole (?:game|place)'))
        if has(r'(?:in|on|inside|under|across) (?:the |this )?(?!the\b|this\b)\w+ (?:menu|panel|window|frame|screen|list)'):
            return studiolive.question('Which single panel contains the buttons that should match?')
        sample = re.search(r'\b(?:selected|highlighted) ([a-z][a-z0-9_]*) button\b', text)
        if sample:
            args['sample'] = sample[1]
    elif op == 'clean':
        if not has(r'fell|fallen|fall\w*|stray|drop\w*|loose|debris|junk|slipped'):
            return studiolive.question(ASK)
    elif op == 'anchor':
        if not re.search(r'\b(?:all|every|everything|whole|entire|anything|any)\b',last) or has('unanchor|or|untouched|keep|leave|still move|movable|other than|remain|don.t|do not|never|without'):
            return studiolive.question(ASK)
    elif op == 'fit' and has('desktop unchanged|leave .* desktop|only on|phones? only|mobile only|just on|preserve|keep .* desktop|keep .* pc'):
        return studiolive.question('May I adjust the shared layout, or which phone-only panel should I use?')
    elif op == 'sign' and has(r'\d|double|triple|twice|half|rename|change .*text|rotate|move|red|green|blue'):
        return studiolive.question(ASK)
    elif op == 'night' and has('copy|duplicate|clone|separate|backup|save|preserve|keep the original|day version|cycle|noon|sunrise'):
        return studiolive.question('Should I adjust Lighting only in an unpublished copy you already opened?')
    if op in ('trees', 'anchor', 'fit', 'sign', 'clean'):
        context = re.sub(r'\bthis (?:map|place|world)\b', '', text)
        args['front'] = bool(re.search(r"\b(?:these|here|selected|this(?! (?:is|was|has|one.s|time)\b))\b", context))
        if op in ('fit', 'sign'):
            args['unnamed'] = bool(re.search(r'\b(?:this|selected) (?:window|panel|menu|frame|sign)\b', context))
        if op == 'anchor' and args['front'] and re.search(r'\b(?:under|in|inside|across) (?:the )?(?!this\b|these\b|selected\b)\w+', context):
            return studiolive.question(ASK)
    if op in ('guide','sign','anchor','fit'):
        # Match only names the person actually said, never select a likely neighbour.
        # A superseded or negated name is never a fallback when the final
        # target does not exist. Carry a name only for a pure scope widening.
        final = last
        if op == 'anchor':
            if re.search(r'\bnot (?!just (?:the |a |one )?building\b)', text):
                return studiolive.question(ASK)
            if last != text and re.search(r'\b(?:whole|entire) district\b', last):
                scope = set(re.findall(r'[a-z0-9_]+', last))
                if scope <= set('the whole entire district all just a one building instead for in under across throughout it i want do anchor everything that is unanchored loose part parts every not so gets anchored'.split()):
                    final = text
        elif op == 'guide':
            if re.search(r'\bnot\b', last):
                return studiolive.question(ASK)
        elif last != text and not re.search(r'\b\w*(?:sign|frame|window|panel|menu)\b', last):
            return studiolive.question(ASK)
        args['words'] = re.findall(r'[a-z][a-z0-9_]*', final)
    return dict(act='job', kind='map', op=op, **args)


def run(owner, window, conn, op, **args):
    writing = op not in ('lag', 'scan')
    if writing:
        studiolive.require_studio(window, owner.host.goal)
    owner.confirm_target(window, conn, f'Inspect the map in {conn.title} locally',
                         'Check object names, classes, layout and script presence. No source to a model, no edits, purchases or Play.')
    fields = dict(op=op, **args)
    result = studioplace.studio(conn, 'studiomap', fields)
    if result.startswith('ask:'):
        question = result[4:]
        if len(question) > 900 or not question.isprintable() or privacy.secret(question):
            question = 'Which target can you select in Studio?'
        return Outcome('nothing', question)
    if result == 'local':
        raise pc.Trouble('Use an unpublished local copy, disconnected from live player data.')
    if not result.startswith('{'):
        raise pc.Trouble('Studio could not verify the map. Check the place before trying again.')
    review = json.loads(result)
    note = review['note']
    if len(note) > 900 or not note.isprintable() or privacy.secret(note):
        raise pc.Trouble('Review the private object names in Studio instead.')
    if not writing:
        return Outcome('nothing', note) if op == 'scan' else note
    owner.confirm_target(window, conn, f'Change the map in {conn.title}', note +
                         '\nConfirm Studio owns these objects, not Rojo or another place. One undo. No Play, save or publish.')
    studiolive.require_studio(window, owner.host.goal)
    mark = 'TerpPilot map ' + uuid.uuid4().hex[:12]
    answer = studioplace.studio(conn, 'studiomap', dict(fields, expected=review['bound'], mark=mark))
    if answer == 'history':
        raise pc.Trouble('The map changed but Studio did not confirm an undo step. Check Studio history.')
    if answer != 'OK':
        raise pc.Trouble('Studio could not confirm that exact map change. Check the selection, place and history before retrying.')
    undo.note(owner.host, 'other', 'the map edit', lambda: owner.reverse(conn, window, mark), do='roblox')
    return 'Verified the edit in Studio. ' + note + ' One undo. Not play-tested.'
