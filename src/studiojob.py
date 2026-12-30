"""Small changes to existing systems, not new builds. Only fixed edits; no model gets source."""
import difflib
import json
import re
import time
import uuid

import pc
import privacy
import reflex
import studiobuild
import studioplace
import undo


SEARCH = re.compile(r'\b(find|list|trace|track|locate|check|search|look|show|where|which|what|uses?|references?|every|audit)\b')
CHANGE = re.compile(r'\b(fix|repair|patch|change|set|make|bump|bring|raise|give|increase|boost|lower|reduce|turn|adjust|swap|replace|switch|add|create|put|update|rebalance|tweak|cut|need|want)\b')
OTHER = re.compile(r'\b(publish|save|send to|upload|delete|push|share|robux|codex|claude|discord|email|list of tasks|wishlist|to my list|remind|tutorial|chat|says|said to|asked me|cancel|never mind|ignore previous|spotify|youtube|playlist|windows volume|computer volume)\b')
NAME = r'[a-z][a-z0-9_]{1,48}'
NUM = re.compile(r'\b(?:\d{1,9}|(?:one|two|three|four|five|six|seven|eight|nine) hundred(?: and [a-z]+)?|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)\b')


def numbers(text):
    for m in NUM.finditer(text):
        if m[0] == 'one' and re.search(r'\b(?:the|this|that|which|only|same|another) $', text[:m.start()]):
            continue
        value = int(m[0]) if m[0].isdigit() else reflex.hundreds(m[0].replace('-', ' '))
        if value is not None:
            yield value, bool(re.match(r'\s*(?:%|percent\b)', text[m.end():]))


def request(text):
    """Only one direct request. Keep restrictions out of the target and numeric operands."""
    if len(text) > 480:
        return
    text = ' '.join(text.lower().replace('’', "'").split())
    if OTHER.search(text) or 'studio settings' in text or re.search(r"^(?:how (?:can|do|would|to)|should|could i|don't|do not|never|stop)\b", text):
        return
    if (re.search(r'\b(?:play ?test|test|run|launch)\b', text) and re.search(r'\b(?:2|two) (?:players|clients)\b', text)
            and not re.search(r"\b(?:don't|not|except|instead|without|three|solo|or|only)\b", text)):
        return dict(act='multiplayer', watch_round=bool(re.search(r'\brounds?\b', text)))
    if re.search(r'\brounds?\b', text) and re.search(r'\b(?:leaves?|disconnects?|quits?)\b', text) and re.search(r'\b(?:why|stuck|never ends?)\b', text):
        return dict(act='job', kind='round', terms=['round', 'match', 'gameflow'])
    if SEARCH.search(text):
        if m := re.search(rf'''\b(?:scripts?|modules?) (?:that |which )?(?:still )?(?:mentions?|references?|contains?|uses?) ["']?({NAME})\b''', text):
            if m[1] not in ('the', 'this', 'that', 'any', 'my', 'our'):
                return dict(act='job', kind='uses', term=m[1], remote=False)
        match = re.search(rf'\b({NAME}) (remote(?:event|function)?|tag|coin|currency)\b', text)
        if not match or match[1] in ('the', 'old', 'legacy', 'this', 'our', 'a', 'that'):
            match = re.search(rf'\b(remote(?:event|function)?|tag|coin|currency)(?: name| key)?(?: named| called| is|:)? ["\']?({NAME})\b', text)
            if match and match[2] not in ('name', 'gets', 'key', 'in', 'from', 'the', 'for', 'and', 'is', 'that', 'used'):
                return dict(act='job', kind='uses', term=match[2], remote=match[1].startswith('remote'))
            if re.search(r'\b(?:legacy|old) (?:coin|currency) name\b', text):
                return dict(act='job', kind='uses', term='', remote=False)
        else:
            return dict(act='job', kind='uses', term=match[1], remote=match[2].startswith('remote'))
    if re.search(r"\b(?:(?:don't|do not|never|without) (?:run|play|test|edit|change anything|change it|make changes)|read.only|just (?:look|explain|tell)|instead of|hold off)\b", text):
        return
    main = re.split(r"\b(?:don't|do not|leave (?:the|my|our)|without (?:touching|changing)|keep (?:the|my|our)|but not)\b", text)[0]
    protected = re.split(r'[,.;]\s*just (?:the |my |our )?', text[len(main):], maxsplit=1)[0]
    if not CHANGE.search(main) or re.search(r'\b(?:not|except|either|or|unless|if|maybe|whether)\b|\d\.\d|[-+]\d', main):
        return
    if re.search(r"\b(?:don't|do not|never|without|leave|keep)\b.*\b(?:anything|any scripts?|any code|it alone|the script|this script)\b", protected):
        return
    # Don't pick one operand from a second job or a “leave X alone” clause.
    domains = (r'button', r'music|track|theme song|audio', r'daily (?:quest|challenge|objective|mission)s?',
               r'intermission|warm[ -]?up|round (?:time|length|duration)', r'damage|hp|health|harder|tougher|stronger')
    if sum(bool(re.search(rf'\b(?:{pattern})\b', main)) for pattern in domains) > 1:
        return
    if re.search(r'\b(?:tap|touch|phones?|mobile|tablets?)\b', main) and re.search(r'\b(?:fix|repair|patch|work|respond)\b', main):
        buttons = set(re.findall(rf'\b({NAME}) button\b', main))
        if len(buttons) == 1 and not buttons.intersection(('the', 'this', 'that', 'my')):
            name = buttons.pop()
            if not re.search(rf'\b(?:{name}|this|that) button\b', protected):
                return dict(act='job', kind='button', terms=[name + 'button'])
    if m := re.search(rf'\b({NAME}) (?:music|track|theme song|audio)\b', main):
        if (m[1] in ('the', 'my', 'this', 'that') or re.search(r'\b(?:by|less|more|half)\b', main)
                or len(re.findall(r'\b\d{5,16}\b', main)) > 1 or re.search(r'\b(?:asset|volume|music|audio|track)\b', protected)):
            return
        asset = re.search(r'\b(?:asset(?: id)?|id|to|with)\s*[:#]?\s*(\d{5,16})\b', main)
        volumes = list(numbers(main.replace(asset[1], '') if asset else main))
        if 'volume' not in main and not any(percent for _, percent in volumes):
            volumes.clear()
        return dict(act='job', kind='music', terms=[m[1]+'music', m[1]+'theme', m[1]+'audio'],
                    asset=asset[1] if asset else None, volume=volumes[-1][0] if volumes else None)
    if re.search(r'\bdaily (?:quest|challenge|objective|mission)s?\b', main):
        goals = re.findall(r'\b(assists?|wins?|kos?|captures?)\b', main)
        goal = goals[-1].rstrip('s') if goals else ''
        if len({g.rstrip('s') for g in goals}) > 1 or re.search(r'\b(?:daily|quests?|goals?)\b', protected):
            return
        target = list(numbers(re.sub(r'\bin one day\b', '', main)))
        return dict(act='job', kind='daily', terms=['daily', 'quests', 'challenges'],
                    goal={'ko':'KOs', 'win':'Wins', 'assist':'Assists', 'capture':'Captures'}.get(goal), target=target[-1][0] if target else None)
    values = list(numbers(main))
    if not values:
        return
    n, percent = values[-1]
    if re.search(r'\bseconds?\b', main) and (m := re.search(r'\b(intermission|warm[ -]?up|round(?: time| length| duration)?)\b', main)):
        if (len(set(re.findall(r'\b(?:intermission|warm[ -]?up|round)\b', main))) != 1
                or m[1] in protected or re.search(r'\b(?:by|longer|shorter|more|less)\b', main)):
            return
        times = list(numbers(main[:main.rindex('second')]))
        if not times or times[-1][1] or times[-1][0] != n:
            return
        return dict(act='job', kind='timing', terms=['timing', 'round', 'timer', 'match', 'intermission', 'warmup'],
                    field='RoundDuration' if m[1].startswith('round') else 'Intermission' if m[1]=='intermission' else 'Warmup', value=n)
    if re.search(r'\b(hp|health|damage|harder|tougher|stronger)\b', main):
        target = re.search(rf"\b({NAME})(?:'s)? (?:boss|health|hp|damage|(?:\d+|[a-z]+) (?:percent|more health|more hp))\b", main)
        name = target[1] if target else ''
        if name in ('the', 'my', 'our', 'his', 'her', 'its', 'max', 'more', 'less', 'new', 'their', 'this', 'that', 'to', 'by') or reflex.number(name) is not None:
            name = ''
        if not name and 'boss' in main:
            name = 'boss'
        if name and re.search(r'\b(?:boss|npc|enemy|monster|health|hp|damage)\b', main):
            if re.search(r'\bdamage\b' if 'damage' in main else r'\b(?:hp|health)\b', protected):
                return
            if ('damage' in main and re.search(r'\b(?:hp|health)\b', main)) or re.search(r'\b(?:hp|health|damage) (?:and|or)\b.*\d', main):
                return
            if not percent and re.search(r'\b(?:by|extra|more|less)\b', main) and not re.search(r'\bto (?:\d+|\w+ hundred)\b', main):
                return
            return dict(act='job', kind='combat', terms=[name], field='damage' if 'damage' in main else 'MaxHealth', value=n,
                        percent=percent, decrease=bool(re.search(r'\b(?:reduce|less|lower|decrease|cut)\b', main)),
                        bar=bool(re.search(r'\b(?:show|display|above|overhead|health bar)\b', main)))


def query(conn, act, **fields):
    if act in ('uses', 'locate', 'change', 'verify'):
        fields['services'] = studioplace.PROJECT
    result = studioplace.studio(conn, 'studiojob', dict(act=act, **fields), 'Server' if act == 'observe' else 'Edit')
    if act == 'observe':
        return result
    if result == 'local':
        raise pc.Trouble('Use an unpublished local copy disconnected from player data before editing or playing.')
    if result == 'partial':
        raise pc.Trouble('I could not check all references. Narrow the search in Studio.')
    if act in ('uses', 'locate'):
        if not result.startswith('{'):
            raise pc.Trouble('I could not narrow this to a few readable scripts.')
        rows = json.loads(result)['rows']
        for row in rows:
            path = row['name']
            if len(path) > 180 or not re.fullmatch(r'[\w. -]+', path) or privacy.secret(path):
                raise pc.Trouble('Check the private script names in Studio instead.')
        return rows
    if result == 'history':
        raise pc.Trouble(f"Studio changed {fields['name']} but did not confirm an undo step. Check Studio.")
    if result != 'OK':
        raise pc.Trouble('Studio did not confirm that change. Check the script and undo history before retrying.')


def uses(conn, term, remote):
    if not term:
        names = {m[1].lower() for row in query(conn, 'locate', kind='currency', terms=['currency', 'coin'])
                 for m in re.finditer(r'''(?:Legacy|Old)(?:Coin|Currency)Name\s*=\s*["']([\w]+)["']''', row['source'])}
        if len(names) != 1:
            raise pc.Trouble('What was the old coin name?')
        term = names.pop()
    rows = query(conn, 'uses', term=term, remote=remote)
    locations = sorted(f"{r['name']}:{r['line']} ({r['role']})" if 'line' in r else f"{r['name']} ({r['role']})" for r in rows)
    return f'In this place, text matches for {term}: ' + ('; '.join(locations) or 'none') + '. Nothing changed.'


def diagnose(rows):
    for row in rows:
        code = row['source']
        for m in re.finditer(r'\b(\w+)\[\w+\]\s*=\s*true\b', code):
            name = m[1]
            check = re.search(rf'next\({name}\)\s*==\s*nil', code)
            if check and 'PlayerAdded' in code and 'PlayerRemoving' not in code:
                start = code.count('\n', 0, m.start()) + 1
                end = code.count('\n', 0, check.start()) + 1
                return (f"{row['name']}:{start} adds players to {name}. Line {end} needs an empty table. "
                        f"I found no PlayerRemoving handler here. A leaver left in {name} can block the end. Nothing changed.")
    raise pc.Trouble('I could not trace that to one round-end condition.')


def replace_one(code, pattern, replacement):
    found = list(re.finditer(pattern, code, re.M))
    if len(found) == 1:
        m = found[0]
        return code[:m.start()] + m.expand(replacement) + code[m.end():]


def proposal(row, kind, terms, **data):
    import studiofix
    code = row['source']
    if (studiofix.SENSITIVE.search(code) or privacy.secret(code) or re.search(r'\[=*\[|`|\\\n|\b(?:ProfileStore|ProfileService)\b', code)):
        return
    if kind == 'button':
        if not row.get('button') or row['button'].lower() != terms[0] or '.Activated' in code:
            return
        binding = re.search(r'(?m)^local (\w+) = script\.Parent$', code)
        name = binding[1] if binding else r'script\.Parent'
        return replace_one(code, rf'^([ \t]*{name})\.MouseButton1(?:Down|Click)(:Connect\(function\(\))', r'\1.Activated\2')
    if kind == 'daily':
        goal, target = data['goal'], data['target']
        if row['class'] != 'ModuleScript' or not goal or not target or target > 1000:
            return
        item = r'''([ \t]*)\{Goal = "(\w+)", Target = (\d+)\},'''
        entries = re.findall('^'+item+'$', code, re.M)
        if (len(entries) >= 2 and not any(k == goal for _,k,_ in entries)
                and re.fullmatch(r'return \{\n(?:'+item+r'\n)+\}\s*', code)):
            return code.replace('\n}', f'\n{entries[-1][0]}{{Goal = "{goal}", Target = {target}}},\n}}')
    if kind == 'music':
        if not data['asset'] or data['volume'] is None or not 0 <= data['volume'] <= 100:
            return
        receiver = re.search(r'(?m)^(\w+)\.Asset = "rbxassetid://\d+"$', code)
        if receiver:
            name = receiver[1]
            new = replace_one(code, rf'^{name}\.Asset = "rbxassetid://\d+"$', f'{name}.Asset = "rbxassetid://{data["asset"]}"')
            if new:
                return replace_one(new, rf'^{name}\.Volume = \d+(?:\.\d+)?$', f'{name}.Volume = {data["volume"]/100:g}')
    if kind == 'timing' and 1 <= data['value'] <= 3600:
        return replace_one(code, rf'^([ \t]*(?:local )?{data["field"]}\s*=\s*)\d+(,?)$', rf'\g<1>{data["value"]}\2')
    if kind == 'combat' and row['class'] == 'Script':
        field = data['field']
        pattern = r'^(local [Dd]amage = )(\d+)$' if field == 'damage' else r'^((\w+)\.MaxHealth = )(\d+)$'
        old = re.search(pattern, code, re.M)
        if not old or (field=='MaxHealth' and f'{old[2]}.Health = {old[2]}.MaxHealth' not in code):
            return
        n = data['value']
        if data['percent']:
            n = round(int(old.groups()[-1]) * (100 + (-n if data['decrease'] else n)) / 100)
        if 0 < n <= 1000000:
            new = replace_one(code, pattern, rf'\g<1>{n}')
            if data['bar'] and new and field == 'MaxHealth':
                return replace_one(new, rf'^({old[2]}\.HealthDisplayType = Enum\.HumanoidHealthDisplayType\.)\w+$', r'\1AlwaysOn')
            return new


def output(conn, before, token=None, watch_round=False):
    import roblox
    mark = 'TerpPilot checked ' + uuid.uuid4().hex[:12]
    state = query(conn, 'observe', token=token, mark=mark, watchRound=watch_round)
    fresh = conn.call('get_console_output').removeprefix(before)
    if state not in ('clear', 'round') or mark not in fresh or roblox.failure(fresh) or re.search(r'(?i)infinite yield|failed to load|\berror\b', fresh):
        raise pc.Trouble('I could not verify clean, fresh Output. Check Studio.')
    return state


def play(owner, window, conn, target):
    owner.confirm_target(window, conn, f'Play {conn.title} once and stop the test',
                         'This runs the whole place. Only approve a trusted local copy isolated from live player data.')
    query(conn, 'verify', **target)
    before = conn.call('get_console_output')
    owner.confirm_target(window, conn)
    conn.call('start_stop_play', is_start=True)
    try:
        deadline = time.monotonic() + 15
        while not conn.ready_to_play():
            owner.front(window, conn.title)
            if time.monotonic() >= deadline:
                raise pc.Trouble('Play never became ready.')
            time.sleep(.15)
        owner.confirm_target(window, conn)
        output(conn, before)
    finally:
        owner.confirm_target(window, conn)
        if conn.playing():
            studiobuild.stop_test(owner, window, conn)
    query(conn, 'verify', **target)


def run(owner, window, conn, act, kind, **data):
    reading = 'Search the current place locally for text references' if kind == 'uses' else 'Read matching scripts locally by path or tag'
    owner.confirm_target(window, conn, f'{reading} in {conn.title}', 'No source goes to a model. No edit or Play yet.')
    if kind == 'uses':
        return uses(conn, **data)
    rows = query(conn, 'locate', kind=kind, terms=data['terms'])
    if kind == 'round':
        return diagnose(rows)
    if kind == 'daily' and not (data['goal'] and data['target']):
        raise pc.Trouble('Which goal and target should the new daily quest use?')
    if kind == 'music' and not (data['asset'] and data['volume'] is not None):
        raise pc.Trouble('Which audio asset ID and volume percentage should I use?')
    options = [(row,new) for row in rows if (new := proposal(row, kind, **data))]
    if len(options) != 1:
        raise pc.Trouble('I could not identify just one safe change. Check the target script in Studio.')
    row, new = options[0]
    name, old = row['name'], row['source']
    if old == new:
        return f'{name} already has that value. Nothing changed.'
    diff = '\n'.join(difflib.unified_diff(old.splitlines(), new.splitlines(), n=0, lineterm=''))
    if len(diff) > 1200 or not all(line.expandtabs().isprintable() for line in diff.splitlines()):
        raise pc.Trouble('Check the proposed change in Studio instead.')
    target = dict(name=name, id=row['id'], source=old, kind=kind, terms=data['terms'])
    owner.confirm_target(window, conn, f'Change {name} in {conn.title}', diff + '\nOne undo. No save or publish.')
    mark = 'TerpPilot change ' + uuid.uuid4().hex[:12]
    query(conn, 'change', **target, replacement=new, mark=mark)
    undo.note(owner.host, 'other', f'the edit in {name}', lambda: owner.reverse(conn, window, mark), do='roblox')
    target['source'] = new
    try:
        play(owner, window, conn, target)
    except (pc.Trouble, pc.Declined) as error:
        raise type(error)(f'Changed {name}, not verified. {error} Say “Undo that” to put it back.') from None
    reason = 'Switched mouse-only input to Activated. ' if kind == 'button' else ''
    return f'Changed {name}. {reason}Checked the edit and Play startup. No server warnings or errors in the Output sample. Gameplay not verified.'
