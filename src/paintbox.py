"""One labelled field in a painted property panel. A changed picture is not a value."""
import re
from decimal import Decimal

PROGRAM = re.compile(r'(?i)(?:blender|gimp(?:-\d+(?:\.\d+)*)?|audacity|obs(?:32|64)?|robloxstudiobeta|godot[^\\/]*)\.exe')
NUMBER = re.compile(r'([+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+))\s*(mm|cm|km|m|px|%|°|deg|Hz|kHz|dB|ms|s|fps)?', re.I)
NAME = re.compile(r'[\w][\w -]{0,63}')
VERIFY = "I couldn't verify the value in that box. Please check it before going on."


def number(text):
    if found := NUMBER.fullmatch(text.strip().replace('−', '-')):
        return Decimal(found[1].replace(',', '.')), (found[2] or '').lower().replace('deg', '°')


def same(expected, shown):
    if value := number(expected):
        return value == number(shown)
    return expected == shown


def entry(old, want):
    """Units are decorations in many spin boxes. Never assume an unshown conversion."""
    was, new = number(old), number(want)
    if was and new:
        if new[1] and new[1] != was[1]:
            raise ValueError('Please give the value in the unit shown in the box.')
        digits = NUMBER.fullmatch(want.strip().replace('−', '-'))[1]
        digits = digits.replace('.', ',') if ',' in old else digits.replace(',', '.')
        return digits, digits + was[1]
    if not was and not new and NAME.fullmatch(want) and NAME.fullmatch(old):
        return want, want
    raise ValueError('I need one plain name or number for that box.')


def requested(row, value, goal):
    """A property label and its value must both be his, not something from the screen."""
    from sight import acts
    label = row['label'].strip(' :')
    if not label or acts(label):
        return False
    field = r'(?:the )?' + re.escape(label) + r'(?: field| box)?'
    goal = goal.strip().rstrip('.!')
    prefix = r'(?:(?:please|can you|could you) )?(?:in [\w -]+, )?'
    order = re.fullmatch(prefix + r'(?:set|change|make|adjust|rename) ' + field + r'(?: to| as|:| =)? (.+)', goal, re.I)
    if not order:
        order = re.fullmatch(prefix + r'(?:put|enter|type) (.+?) (?:in|into) ' + field, goal, re.I)
    if not order:
        return False
    try:
        _, expected = entry(row['value'], value)
        _, spoken = entry(row['value'], order[1].strip('"“”'))
    except ValueError:
        return False
    return same(expected, spoken)


def panel(window):
    return not hasattr(window, 'tap') and PROGRAM.fullmatch(getattr(window, 'app', '') or '')


def crop(page, box, reader, scale):
    """Read only the interior. The label and its neighbours are not part of the value."""
    import cv2
    x, y, r, b = box
    part = page[y + 2:b - 2, x + 2:r - 2]
    if not part.size:
        return ''
    large = cv2.resize(part, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale != 1 else part
    large = cv2.copyMakeBorder(large, 24, 24, 24, 24, cv2.BORDER_REPLICATE)
    lines = reader.words(cv2.imencode('.bmp', large)[1].tobytes())
    return ' '.join(word[0] for line in lines for word in line)


def slider(page, box, reader, text):
    """Windows sometimes reads a percent sign as 0/0 or small decimal digits as letters.
    Re-read a likely value at larger scale, never substitute a guessed digit."""
    if number(text):
        return text
    if re.fullmatch(r'(?i)[+-]?[0-9oIl]+(?:[.,][0-9oIl]+)?\s*(?:0/0|[a-z]{1,3})', text):
        for scale in (1.5, 4):
            enlarged = crop(page, box, reader, scale)
            if number(enlarged):
                return enlarged


def accepted(window, row, expected):
    """After the program has accepted and formatted it. A different number is a refusal."""
    view = window.sight
    page = view.shot(window)
    if view.place != (view.corner, view.k, view.size) or page.shape != view.read.shape:
        return False
    wanted = number(expected)
    for scale in (3, 1.5, 4):
        shown = crop(page, row['box'], window.eyes, scale)
        if same(expected, shown):
            return True
        if actual := number(shown):
            if not wanted or actual[0] != wanted[0] or actual[1]:
                return False
        elif shown == row['value']:
            return False
    return False


def fill(hand, window, point, row, value):
    """Only after pilot.act and a fresh target check. No paste, script or dialog acceptance."""
    import borrow
    import native
    from pc import Trouble
    old = row['value']
    typed, expected = entry(old, value)
    hwnd = window.at['window_id']
    def guard():
        hand.guard()
        if hand.backend.front() != hwnd or hand.where() != point:
            raise ValueError(VERIFY)
    def selected(clip):
        guard()
        hand.chord([17, 65])
        hand.pause(.06)
        guard()
        copied = clip.copied(lambda: hand.chord([17, 67]))
        guard()
        if copied is None or clip.owed:
            raise ValueError(VERIFY)
        return copied
    blender = window.app.casefold() == 'blender.exe' and native.kind(hwnd) != '#32770'
    try:
        with borrow.Clip(window) as clip:
            hand.move(*point, target=True)
            hand.pause(.08)
            guard()
            if blender and number(old):       # Ctrl+click opens the number without dragging it
                hand.key(17)
                try:
                    hand.click(*point)
                finally:
                    hand.key(17, False)
            else:
                hand.click(*point, count=2)
            hand.pause(.14)
            prior = selected(clip)
            if not same(old, prior) and not (number(old) and number(prior) == (number(old)[0], '')):
                if (number(old) or old.casefold() != prior.casefold()
                        or prior != crop(window.sight.read, row['box'], window.eyes, 3.5)):
                    raise ValueError('I could not confirm the original value in this box, so I did not type.')
            progress = hand.plain(typed)
            hand.pause(.09)
            copied = selected(clip)
            if not same(typed, copied) and not same(expected, copied):
                raise ValueError(VERIFY)
            hand.chord([13 if blender else 9])
            hand.pause(.16)
            guard()
            if not accepted(window, row, expected):
                raise ValueError(VERIFY)
            guard()
            progress.exact, progress.verified = True, len(typed)
            return progress
    except (Trouble, OSError, ImportError, RuntimeError) as e:
        raise ValueError(VERIFY) from e
