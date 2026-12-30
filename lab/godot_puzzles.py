"""Makes src/godot/play/puzzles.json: small pushing and sliding puzzles, each solved here before it goes in.

python lab/godot_puzzles.py [how many of each]
"""
import collections
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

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


def one(job):
    kind, seed = job
    dice = random.Random(f'{kind} {seed}')
    ice, push = kind != 'push', kind != 'slide'
    many = 1 + seed % 3 if push else 0
    wide, high = dice.randint(8, 11) + 2, dice.randint(5, 7) + 2
    best = None
    for _ in range(60):
        grid = [['#' if x in (0, wide - 1) or y in (0, high - 1) else ' ' for x in range(wide)] for y in range(high)]
        inside = [(x, y) for x in range(1, wide - 1) for y in range(1, high - 1)]
        for x, y in dice.sample(inside, dice.randint(6, 11) if ice else dice.randint(4, 9)):
            grid[y][x] = '#'
        core = [(x, y) for x, y in inside if 1 < x < wide - 2 and 1 < y < high - 2 and grid[y][x] == ' ']
        if len(core) < many:
            continue
        put = list(zip('$' * many, dice.sample(core, many)))
        free = [p for p in inside if grid[p[1]][p[0]] == ' ' and p not in [q for _, q in put]]
        letters = '@' + '.' * many + ('' if push else '>')
        put += zip(letters, dice.sample(free, len(letters)))
        for c, (x, y) in put:
            grid[y][x] = c
        rows = [''.join(row) for row in grid]
        way = solve(rows, ice, 12000)
        if way and 5 <= len(way) <= 34 and (best is None or len(way) > len(best[1])):
            best = '|'.join(rows), way
    return kind, best


def main(count):
    jobs = [(kind, seed) for kind in ('push', 'icepush', 'slide') for seed in range(count)]
    out = collections.defaultdict(dict)
    with ProcessPoolExecutor() as pool:
        for kind, best in pool.map(one, jobs, chunksize=2):
            if best:
                out[kind][best[0]] = best[1]
    rows = {kind: sorted(found.items(), key=lambda item: (len(item[1]), item)) for kind, found in out.items()}
    path = Path(__file__).resolve().parents[1] / 'src' / 'godot' / 'play' / 'puzzles.json'
    path.write_text('{' + ',\n'.join(f'{json.dumps(kind)}: [\n' + ',\n'.join(json.dumps(row) for row in found) + ']' for kind, found in rows.items()) + '}\n', 'utf-8', newline='\n')
    print({kind: [len(way) for _, way in found] for kind, found in rows.items()})


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 70)
