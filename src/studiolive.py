"""Closed forms for server-owned schedules, roster entries and read-only investigations."""
from pathlib import Path
import re

import pc
import psutil
from outcome import Outcome

IDENT = r'[A-Za-z][A-Za-z0-9_]{1,47}'
DAYS = 'monday tuesday wednesday thursday friday saturday sunday'.split()
COPY = re.compile(r'\b(?:copy|clone|duplicate|variant|based on|derived from|modeled after|like the|using the|template|another|new)\b')
ECONOMY = re.compile(r'\b(?:coins?|currency|currencies|rewards?|prices?|payouts?|robux|purchases?|game ?pass(?:es)?|data ?stores?|saved (?:data|profiles?|players?))\b', re.I)
PROTECTED_SOURCE = re.compile(r'coin|currency|reward|price|payout|robux|purchase|marketplace|gamepass|datastore|profilestore|profileservice|receipt',re.I)
READS = {'trade', 'profile', 'pets', 'migration'}


def question(message):
    return dict(act='job', kind='clarify', message=message)


def request(original, text):
    if re.search(r'\b(?:migrat\w*|renam(?:e|ing)|convert|move|replace|dry[ -]?run)\b', text) and re.search(r'\b(?:profiles?|defaults?|data ?stores?)\b', text):
        keys = re.search(rf'\b(?:rename|renaming|migrate|move|convert)(?: of)? (?:the )?({IDENT})(?: currency| key| field)? (?:to|into) ({IDENT})\b', original, re.I)
        if keys and re.search(r'\b(?:dry[ -]?run|on a copy|preview|simulate)\b', text):
            return dict(act='job', kind='migration', terms=['profile', 'profiles', 'defaults'], keys=keys.groups())
        return question('I never migrate live data. Which old and new keys should I preview on a copy of the profile defaults?')
    if 'profiler' in text or 'microprofile' in text:
        fields = re.findall(rf'\b({IDENT})\s*(?:(?:is )?(?:at|taking|using|eating|costs?|takes) |[:=]\s*)?(\d+(?:\.\d+)?)\s*(?:ms|milliseconds?)\b', original, re.I)
        if fields and re.search(r'\b(?:lag\w*|cost\w*|slow\w*|bottleneck|chugging|expensive|spike\w*|hotspot)\b', text):
            costs = sorted(((float(value),name) for name,value in fields),reverse=True)
            if len(costs)>1 and costs[0][0]==costs[1][0]:
                return question('Two profiler labels tie. Which one should I inspect?')
            cost,label=costs[0]
            return dict(act='job', kind='profile', terms=[label.lower()], cost=cost, label=label)
    if re.search(r'\btrad(?:es?|ing)\b', text) and re.search(r'\b(?:twice|dupe\w*|duplicat\w*|same item|reconnect\w*)\b', text):
        return dict(act='job', kind='trade', terms=['trade', 'trades', 'trading'])
    if re.search(r'\bpets?\b', text) and re.search(r'\b(?:lost|lose|losing|gone|disappear\w*|missing|vanish\w*)\b', text):
        return dict(act='job', kind='pets', terms=['pets','pet','profiles','profile'])
    if re.search(r'\bremote(?: event|event|function)?\b', text) and re.search(r'\b(?:find|locate|trace|search|where|list|show|both ends)\b',text):
        m = re.search(rf'\b(?:both ends of|remote (?:event|function) (?:called|named)) ({IDENT})\b', original, re.I)
        if m and m[1].lower() not in ('it','that','this','the','our','my','a','an'):
            return dict(act='job', kind='uses', term=m[1].lower(), remote=True)
    if re.search(r"\b(?:don't|do not|never|without) (?:edit|change anything|write|play|test|run)|\b(?:read.only|just (?:look|tell|explain)|instead of|hold off)\b", text):
        return
    action = re.split(r"\b(?:don't touch|do not touch|leave the|without changing)\b", text)[0]
    if re.search(r'\b(?:coins?|currency|prices?|rewards?|payouts?)\b',action) and re.search(r'\b(?:weekend|weekday|event|double[ds]?|bonus)\b',action):
        return question('I left player data and rewards unchanged. Which server rule, schedule and reward limits should I review?')
    if re.search(r'\b(?:boss|enemy|npc|monster)\b', text) and COPY.search(text):
        # Creation and mutation are disjoint. Never use the template as an edit target.
        dest = re.search(rf'\b(?:boss|enemy|npc|monster) (?:called|named) ({IDENT})\b', original, re.I)
        donor = re.search(rf'\b(?:copy of|clone of|from|based on|built off|like) (?:the )?({IDENT})\b', original, re.I)
        values = re.split(r"\b(?:keep|leave|without changing|don't change)\b",text)[0]
        hp = re.findall(r'\b(\d{1,7}) (?:health|hp)\b', values)
        if len(hp)>1 and not re.search(r'\b(?:actually|no|meant|instead|sorry|wait)\b',values):
            return question('I left the template alone. How much HP should the new boss have?')
        if (dest and donor and hp and 0 < int(hp[-1]) <= 1000000 and donor[1].lower() != dest[1].lower()
                and dest[1] not in 'and break do else elseif end false for function if in local nil not or repeat return then true until while'.split()
                and re.search(r'\b(?:make|copy|clone|create|add|give|build|spawn|want|need)\b',text)
                and not re.search(r"\b(?:don't|not|without|or|except|damage|speed|reward|attack|ability)\b", values)):
            return dict(act='job', kind='roster', terms=['roster'], donor=donor[1], dest=dest[1], hp=int(hp[-1]))
        return question('I left the original alone. Which template, new boss name and HP should I use for a new roster entry?')
    if re.search(r'\b(?:event|schedule)\b', text) and re.search(r'\b(?:utc|server time|weekend|friday|sunday)\b', text):
        event = re.search(rf'\b({IDENT}) event\b', original, re.I)
        slots = re.findall(r'\b('+'|'.join(DAYS)+r') (?:at )?([01]?\d|2[0-3]):([0-5]\d)\b', text)
        if (event and 'utc' in text and len(slots)>=2 and re.search(r'\b(?:set|change|schedule|run|start|end)\b', text)
                and not re.search(r"\b(?:don't|except|instead of|only once|next|am|pm|est|pst|local time|or)\b", text)
                and (len(slots)==2 or len(slots)>3 and slots[0]==slots[-2] and re.search(r'\b(?:no|actually|scratch that|meant)\b', text))):
            start,end = [(DAYS.index(day)*24+int(h))*60+int(m) for day,h,m in slots[-2:]]
            if start < end:
                return dict(act='job', kind='schedule', terms=['schedule'], event=event[1], start=start, end=end)
        return question('Which event and recurring UTC start and end weekdays and times should I use?')
    if re.search(r'\b(?:mobile|phones?|touch)\b', text) and re.search(r'\b(?:inset|layout|overlap\w*|position)\b', text):
        main = re.split(r"\b(?:don't|leave|keep|without)\b", text)[0]
        buttons = set(re.findall(rf'\b({IDENT}) button\b',main))
        inset = re.findall(r'\b(\d{1,3})[ -]?(?:px|pixels?) right inset\b',main)
        if (len(buttons)==1 and len(inset)==1 and int(inset[0])<=128
                and re.search(r'\b(?:set|change|move|nudge|adjust|give|use|put|make|fix|needs?|want|shift|bump)\b',main)
                and not re.search(r'\b(?:left|top|bottom|desktop|not|or|except)\b',main)
                and not re.search(r'\b(?:same|that|this|'+next(iter(buttons))+r') button\b',text[len(main):])):
            return dict(act='job',kind='layout',terms=[buttons.pop()+'layout'],value=int(inset[0]))
        return question('Which button and mobile right inset in pixels should I change?')


def proposal(code, kind, data, replace_one):
    if kind=='schedule':
        entry = r'^(\s*'+re.escape(data['event'])+r' = \{StartUTC = )\d+(, EndUTC = )\d+(\},)$'
        return replace_one(code,entry,rf'\g<1>{data["start"]}\g<2>{data["end"]}\3')
    if kind=='layout':
        return replace_one(code,r'^([ \t]*MobileRightInset = )\d+,$',rf'\g<1>{data["value"]},')
    if kind=='roster':
        item = r'([ \t]+)('+IDENT+r') = \{Template = "('+IDENT+r')", Health = (\d+)\},'
        if not re.fullmatch(r'return \{\n(?:'+item+r'\n)+\}\s*',code):
            return
        entries = re.findall(item,code)
        originals = [row for row in entries if row[1].casefold()==data['donor'].casefold()]
        if (len(originals)!=1 or any(row[1].casefold()==data['dest'].casefold() for row in entries)
                or originals[0][1]!=originals[0][2]):
            return
        indent,key,template,_=originals[0]
        line = f'{indent}{data["dest"]} = {{Template = "{template}", Health = {data["hp"]}}},'
        return code.replace('\n}', '\n'+line+'\n}')


def investigate(owner, window, conn, rows, kind, data):
    if kind=='migration':
        old,new=data['keys']
        # Parse only a literal defaults table, never require project code or connect to a store.
        field = r'('+IDENT+r')\s*=\s*(\d{1,15})'
        candidates = [r for r in rows if r['class']=='ModuleScript' and re.fullmatch(
            r'\s*return\s*\{\s*Default\s*=\s*\{\s*'+field+r'(?:\s*,\s*'+field+r')*\s*,?\s*\}\s*\}\s*',r['source'])]
        if len(candidates)!=1:
            return Outcome('nothing','Which single plain profile defaults module should I use for the preview?')
        row=candidates[0]
        pairs=re.findall(field,row['source'])
        defaults=dict(pairs)
        if len(pairs)!=len(defaults) or old not in defaults or new in defaults or len(defaults)>50:
            raise pc.Trouble('The source key must exist once and the destination must be unused. No changes.')
        owner.confirm_target(window,conn,f'Dry run {old} → {new} on a copy of {row["name"]}',
                             f'Copy the default value to {new}, remove {old}, then reverse and compare every key. No player records, Studio edits or writes.')
        copy=defaults.copy()
        copy[new]=copy.pop(old)
        if old in copy or copy[new]!=defaults[old]:
            raise pc.Trouble('The copy did not migrate safely.')
        copy[old]=copy.pop(new)
        if copy!=defaults:
            raise pc.Trouble('Reversal did not restore the copy.')
        return f'{row["name"]}: dry run only. Renamed {old} to {new} on a copy; reversed {new} to {old} and matched all {len(defaults)} defaults. No live data or scripts changed.'
    results=[]
    for row in rows:
        code=row['source']
        if kind=='trade':
            match=re.search(r'(?m)^local (\w+) = \{\}$',code)
            if not match or not re.search(rf'{match[1]}\[tradeId\]', code) or 'table.insert(' not in code or 'DataStore' in code:
                continue
            reason='The tradeId check is local to one server. I see no persistent completion check here. Confirm atomic, idempotent settlement across servers before crediting an item.'
        elif kind=='pets':
            match=re.search(r'(?m)^\s*return (\w+)\.Inventory\.Pets$',code)
            if not match or f'if {match[1]} then' not in code or 'return {}' not in code:
                continue
            reason='Returning profiles read Inventory.Pets without checking for older records missing that field or Inventory. New profiles get an empty table. This could hide pets; it does not prove deletion.'
        else:
            if row['name'].rsplit('.',1)[-1].casefold()!=data['label'].casefold():
                continue
            match=re.search(r'workspace:GetDescendants\(\)',code)
            if not match or not re.search(r'\bfor\b[^\n]+\bdo\b',code[:match.start()]):
                continue
            reason=f'{data["label"]}: {data["cost"]:g} ms in the supplied sample. GetDescendants scans the workspace in a loop. Cache or index the targets, then profile again to confirm.'
        line=code.count('\n',0,match.start())+1
        results.append(f'{row["name"]}:{line}. {reason} Nothing changed.')
    if len(results)!=1:
        return Outcome('nothing','I could not isolate one cause. Which script should I inspect?')
    return results[0]


def require_studio(window, order):
    """A connected Studio may only be a generated mirror. Never infer disk write authority."""
    if re.search(r'(?i)\b(?:rojo|sourcemap|sync(?:ed|ing)? from|on disk|filesystem|shared package|other places?)\b',order):
        raise pc.Trouble('Check the source project first. I did not change Studio or any files.')
    try:
        args=psutil.Process(window.at['pid']).cmdline()
    except (psutil.Error,OSError):
        # A place opened after startup may also have no file path. Require explicit
        # source ownership on the review card even if no local project is visible.
        return
    for arg in args[1:]:
        place=Path(arg)
        if place.is_absolute() and place.suffix.lower() in ('.rbxl','.rbxlx'):
            for folder in (place.parent,place.parent.parent):
                if any(folder.glob('*.project.json')):
                    raise pc.Trouble('A Rojo project is beside this place. Edit its mapped source files and sync, not the Studio mirror. Neither side changed.')
