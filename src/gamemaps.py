"""Puzzles that can certainly be solved. The pushing ones come from a file that lab/godot_puzzles.py made and solved."""
import json
from pathlib import Path

STORE = Path(__file__).with_name('godot') / 'play' / 'puzzles.json'
STEP = dict(U=(0, -1), D=(0, 1), L=(-1, 0), R=(1, 0))


def walked(rows, way, ice):
    """The cells the hero passes on this way, where he ends, and where the blocks are then."""
    grid = [list(row) for row in rows]
    x, y = next((row.index('@'), i) for i, row in enumerate(rows) if '@' in row)
    boxes, marks = ({(a, b) for b, row in enumerate(rows) for a, c in enumerate(row) if c == mark} for mark in '$.')
    shut = lambda p: grid[p[1]][p[0]] == '#'
    cells = []
    for key in way:
        dx, dy = STEP[key]
        while True:
            n = x + dx, y + dy
            if shut(n):
                break
            if n in boxes:
                to = n[0] + dx, n[1] + dy
                if shut(to) or to in boxes:
                    break
                while ice and to not in marks and not shut((to[0] + dx, to[1] + dy)) and (to[0] + dx, to[1] + dy) not in boxes:
                    to = to[0] + dx, to[1] + dy
                boxes = boxes - {n} | {to}
                if ice:
                    break
            x, y = n
            cells.append(n)
            if not ice or grid[y][x] == '>':
                break
    return cells, (x, y), boxes


def maps(dice, levels, *, ice=False, push=True, prizes=0, door=False):
    """(maps, ways): each level a little harder than the one before. Prizes lie on the way that is known, a door at its end."""
    store = json.loads(STORE.read_text('utf-8'))['slide' if not push else 'icepush' if ice else 'push']
    chosen = [store[min(len(store) - 1, int((i + dice.random()) * len(store) / levels * (.5 + .5 * levels / 10)))] for i in range(levels)]
    chosen = sorted({row: way for row, way in chosen}.items(), key=lambda item: len(item[1]))
    spare = [row for row in store if row[0] not in dict(chosen)]
    chosen = sorted([*chosen, *spare[:levels - len(chosen)]], key=lambda item: len(item[1]))
    out, ways = [], []
    for text, way in chosen:
        rows = [list(row) for row in text.split('|')]
        cells, end, boxes = walked(text.split('|'), way, ice)
        if door and push:
            # When all is in place, a few steps on to the way out
            came, line = {end: ''}, [end]
            for x, y in line:
                for key, (a, b) in STEP.items():
                    n = x + a, y + b
                    while ice and rows[n[1]][n[0]] != '#' and rows[n[1] + b][n[0] + a] != '#' and n not in boxes:
                        n = n[0] + a, n[1] + b
                    if rows[n[1]][n[0]] != '#' and n not in boxes and n not in came:
                        came[n] = came[x, y] + key
                        line.append(n)
            far = [c for c in line if rows[c[1]][c[0]] == ' ' and len(came[c]) < 9]
            if far:
                rows[far[-1][1]][far[-1][0]] = '>'
                way += came[far[-1]]
        free = [c for c in dict.fromkeys(cells) if rows[c[1]][c[0]] == ' ' and c != end]
        for x, y in dice.sample(free, min(prizes, len(free))):
            rows[y][x] = '*'
        out.append('|'.join(''.join(row) for row in rows))
        ways.append(way)
    return out, ways


def beams(dice, levels, wide=11, high=6):
    """Mirrors on a board. The light starts at the left; a mirror sends it round one corner or the other."""
    out, ways = [], []
    while len(out) < levels:
        want = 3 + len(out)
        start = dice.randint(0, high - 1)
        x, y, way, turns, used = -1, start, (1, 0), {}, {(-1, start)}
        for _ in range(want):
            run = [(x + way[0] * k, y + way[1] * k) for k in range(1, 9)]
            free = []
            for p in run:
                if p in used or not (0 <= p[0] < wide and 0 <= p[1] < high):
                    break
                free.append(p)
            stops = [p for i, p in enumerate(free) if i >= 1]
            if not stops:
                break
            stop = dice.choice(stops[-4:])
            used.update(free[:free.index(stop) + 1])
            kind = dice.randint(0, 1)
            after = (-way[1], -way[0]) if kind == 0 else (way[1], way[0])
            edge = stop[0] + 2 * after[0], stop[1] + 2 * after[1]
            if not (0 <= edge[0] < wide and 0 <= edge[1] < high):
                kind = 1 - kind
                after = -after[0], -after[1]
            turns[stop] = kind
            (x, y), way = stop, after
        if len(turns) < want:
            continue
        end = [p for p in ((x + way[0] * k, y + way[1] * k) for k in range(1, 9)) if 0 <= p[0] < wide and 0 <= p[1] < high]
        end = end[:next((i for i, p in enumerate(end) if p in used), len(end))]
        if len(end) < 2:
            continue
        goal = dice.choice(end[1:])
        used.update(end)
        spare = [(a, b) for a in range(wide) for b in range(high) if (a, b) not in used]
        false = {p: dice.randint(0, 1) for p in dice.sample(spare, min(4, len(spare)))}
        wrong = {p: 1 - k if i % 3 != 2 else k for i, (p, k) in enumerate(turns.items())}
        shown = sorted({**wrong, **false}.items(), key=lambda item: (item[0][1], item[0][0]))
        out.append(f'{start}|{goal[0]},{goal[1]}|' + ';'.join(f'{a},{b},{k}' for (a, b), k in shown))
        ways.append({f'{a},{b}': k for (a, b), k in turns.items()})
    return out, ways


def pipes(dice, levels):
    """Pieces of pipe on a board, turned at random. One way from the left edge to the right one can certainly be made."""
    out, ways = [], []
    side = ((0, -1), (1, 0), (0, 1), (-1, 0))
    while len(out) < levels:
        wide, high = min(5 + (len(out) + 1) // 2, 9), min(4 + len(out) // 3, 6)
        first, last = dice.randrange(high), dice.randrange(high)
        way, seen = [(0, first)], {(0, first)}
        while way and way[-1] != (wide - 1, last):
            x, y = way[-1]
            near = [(x + a, y + b) for a, b in side if 0 <= x + a < wide and 0 <= y + b < high and (x + a, y + b) not in seen]
            if near:
                # More often on towards the other side than back
                way.append(dice.choice([p for p in near for _ in range(3 if p[0] >= x else 1)]))
                seen.add(way[-1])
            else:
                way.pop()
        if len(way) > wide + high + 2:
            continue
        right = {}
        for i, (x, y) in enumerate(way):
            before, after = way[i - 1] if i else (-1, y), way[i + 1] if i + 1 < len(way) else (wide, y)
            right[x, y] = sum(1 << side.index((a - x, b - y)) for a, b in (before, after))
        cells = {(x, y): right.get((x, y)) or dice.choice((5, 3, 3, 7)) for x in range(wide) for y in range(high)}
        for c, mask in cells.items():
            turns = dice.randrange(4) if c not in right else dice.choice((1, 3))
            cells[c] = (mask << turns | mask >> 4 - turns) & 15
        out.append(f'{first},{last}|' + '|'.join(''.join(f'{cells[x, y]:x}' for x in range(wide)) for y in range(high)))
        ways.append({f'{x},{y}': mask for (x, y), mask in right.items()})
    return out, ways


def thorns(text, way, dice, many):
    """The map with some cells to keep away from. None lies where the known way or a block goes; the first is next to the hero if it can."""
    rows = [list(row) for row in text.split('|')]
    cells, *_ = walked(text.split('|'), way, False)
    start = next((row.index('@'), y) for y, row in enumerate(rows) if '@' in row)
    used = {start, *cells} | {(x + a, y + b) for x, y in cells for a, b in STEP.values() if rows[y + b][x + a] in '$&'}
    x, y = start
    for key, cell in zip(way, cells):           # where a block is pushed to is one further than the hero comes
        used.add((cell[0] + STEP[key][0], cell[1] + STEP[key][1]))
    free = [(a, b) for b, row in enumerate(rows) for a, c in enumerate(row) if c == ' ' and (a, b) not in used]
    dice.shuffle(free)
    free.sort(key=lambda p: abs(p[0] - x) + abs(p[1] - y) != 1)
    for a, b in free[:many]:
        rows[b][a] = '^'
    return '|'.join(map(''.join, rows))


def mates(text, way, ice=False):
    """Which place each block ends on when the level is solved this way, both counted in reading order."""
    rows = text.split('|')
    find = lambda marks: [(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c in marks]
    boxes, marks, (x, y) = find('$&'), find('.&'), find('@')[0]
    shut = lambda p: rows[p[1]][p[0]] == '#'
    for key in way:
        dx, dy = STEP[key]
        n = x + dx, y + dy
        if shut(n):
            continue
        if n in boxes:
            to = n[0] + dx, n[1] + dy
            if shut(to) or to in boxes:
                continue
            boxes[boxes.index(n)] = to
        x, y = n
    return [marks.index(b) for b in boxes] if set(boxes) == set(marks) else []


def links(dice, levels):
    """Pairs of dots with a line for each that crosses no other: (maps, the same with the lines)."""
    out, ways = [], []
    while len(out) < levels:
        side, pairs = min(5 + (len(out) + 1) // 3, 8), min(3 + len(out) // 2, 8)
        free = {(x, y) for x in range(side) for y in range(side)}
        lines = []
        for _ in range(pairs * 8):
            if len(lines) == pairs or not free:
                break
            line = [dice.choice(sorted(free))]
            for _ in range(dice.randint(4, side + 5)):
                x, y = line[-1]
                # One step on, never beside an earlier part of the same line: then the way is no detour
                near = [p for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if p in free and p not in line and sum(abs(p[0] - a) + abs(p[1] - b) == 1 for a, b in line) == 1]
                if not near:
                    break
                line.append(dice.choice(near))
            if len(line) >= 4:
                lines.append(line)
                free -= set(line)
        if len(lines) < pairs:
            continue
        cells = {p: chr(65 + i) for i, line in enumerate(lines) for p in line}
        ends = {p for line in lines for p in (line[0], line[-1])}
        out.append('|'.join(''.join(cells[x, y] if (x, y) in ends else '.' for x in range(side)) for y in range(side)))
        ways.append('|'.join(''.join(cells.get((x, y), '.') for x in range(side)) for y in range(side)))
    return out, ways
