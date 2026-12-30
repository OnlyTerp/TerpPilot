"""Small puzzles that can certainly be solved: made here, and solved here before anybody sees them."""
import collections

WAYS = dict(U=(0, -1), D=(0, 1), L=(-1, 0), R=(1, 0))


def solve(rows, ice, most=60000):
    """The shortest way through one map, or None."""
    wall, boxes, marks, prizes, door, me = set(), [], set(), set(), None, None
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == '#':
                wall.add((x, y))
            elif c == '@':
                me = x, y
            elif c == '$':
                boxes.append((x, y))
            elif c == '.':
                marks.add((x, y))
            elif c == '*':
                prizes.add((x, y))
            elif c == '>':
                door = x, y
    wide, high = len(rows[0]), len(rows)
    shut = lambda p: p in wall or not (0 <= p[0] < wide and 0 <= p[1] < high)
    first = me, frozenset(boxes), frozenset(prizes)
    came, line = {first: ''}, collections.deque([first])
    while line and len(came) < most:
        state = line.popleft()
        me, boxes, left = state
        if marks <= boxes and not left and (door is None or me == door):
            return came[state]
        for key, (dx, dy) in WAYS.items():
            x, y = me
            now, rest, moved = set(boxes), set(left), False
            while True:
                n = x + dx, y + dy
                if shut(n):
                    break
                if n in now:
                    to = n[0] + dx, n[1] + dy
                    if shut(to) or to in now:
                        break
                    while ice and to not in marks:
                        more = to[0] + dx, to[1] + dy
                        if shut(more) or more in now:
                            break
                        to = more
                    now.remove(n)
                    now.add(to)
                    moved = True
                    if ice:
                        break
                x, y = n
                moved = True
                rest.discard(n)
                if not ice or n == door and not rest:
                    break
            new = (x, y), frozenset(now), frozenset(rest)
            if moved and new not in came:
                came[new] = came[state] + key
                line.append(new)


def maps(dice, levels, *, ice=False, push=True, prizes=0, door=False):
    """(maps, ways): each level a little harder than the one before."""
    out, ways = [], []
    for turn in range(levels * 3):
        level = len(out)
        if level == levels:
            break
        wide, high = min(9 + level // 2, 12) + 2, min(6 + level // 3, 7) + 2
        best = None
        for _ in range(160):
            grid = [['#' if x in (0, wide - 1) or y in (0, high - 1) else ' ' for x in range(wide)] for y in range(high)]
            inside = [(x, y) for x in range(1, wide - 1) for y in range(1, high - 1)]
            core = [(x, y) for x, y in inside if 1 < x < wide - 2 and 1 < y < high - 2]
            for x, y in dice.sample(inside, dice.randint(6, 9 + level // 2) if ice else dice.randint(4, 8)):
                grid[y][x] = '#'
            many = min(1 + (level + 1) // 2, 3) if push else 0
            put = []
            if push:
                put += zip('$' * many, dice.sample(core, many))
            free = [p for p in inside if p not in [q for _, q in put] and grid[p[1]][p[0]] == ' ']
            letters = '@' + '.' * many + '*' * prizes + ('>' if door else '')
            if len(free) < len(letters):
                continue
            put += zip(letters, dice.sample(free, len(letters)))
            for c, (x, y) in put:
                grid[y][x] = c
            rows = [''.join(row) for row in grid]
            way = solve(rows, ice, 9000)
            wanted = 7 + 3 * level
            if way and (best is None or abs(len(way) - wanted) < abs(len(best[1]) - wanted)):
                best = rows, way
                if len(way) >= wanted and len(way) <= wanted + 6:
                    break
        if best:
            out.append('|'.join(best[0]))
            ways.append(best[1])
    order = sorted(range(len(out)), key=lambda i: len(ways[i]))
    return [out[i] for i in order], [ways[i] for i in order]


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
