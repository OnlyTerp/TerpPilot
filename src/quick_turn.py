"""One local request, one bound window. A proposal is never an action or a proof."""
import queue
import re
import threading
import time
from typing import NamedTuple

import chess_history
import fresh
import horizon
import screenpower
from letgo import Halt


class Changed(Exception):
    pass


# A complete local command, not a verb from the planner or from a page.
# The only continuations are a fixed notice or scrolling the same window.
CONDITIONS = (
    (r'build (?:finishes|ends|is done)', r'building|build (?:running|in progress)', ('Build succeeded', 'Build complete', 'Build finished')),
    (r'chat (?:replies|answers)', r'typing|waiting for (?:a )?reply', ('New message', 'Reply received')),
    (r'page (?:loads|finishes loading)', r'loading(?: page)?', ('Page loaded', 'Loading complete')),
    (r'(?:coding )?agent (?:asks(?: for input)?|needs (?:me|input))', r'working|agent working',
     ('Needs your input', 'Waiting for your input', 'Needs you')),
)


WHEN = r'(?:when|once|as soon as) (?:this |the )?([a-z ]+?)'
ACTION = r'(tell me|let me know|scroll down)'


def order(goal):
    line = ' '.join(goal.lower().split()).removeprefix('please ').rstrip('.!')
    if match := re.fullmatch(WHEN + r',? (?:then )?' + ACTION, line):
        return match.groups()
    if match := re.fullmatch(ACTION + ' ' + WHEN, line):
        return match[2], match[1]
    return None


def status(window, pattern):
    # Browser text is in body, not the index of actionable controls. Width can
    # change with the words, but never follow an indicator across the page.
    source = getattr(window, 'body', None)
    if source is None:
        source = window.rows.values()
    found = None
    for row in source:
        if (row.get('role') not in ('Text', 'StatusBar') or not row.get('at')
                or row.get('is_password') or row.get('seen')):
            continue
        label = str(row.get('label') or row.get('value') or '').strip().rstrip('.…!')
        if pattern.fullmatch(label):
            if found:
                return None
            found = row.get('id'), row['role'], tuple(row['at'][:2]), label
    return found


def prepare(window, goal):
    request = order(goal)
    if not request or not horizon.current_rows(window):
        return None
    scroll = request[1] == 'scroll down'
    if scroll and not hasattr(window, 'tap'):
        return None
    for condition, busy, outcomes in CONDITIONS:
        if re.fullmatch(condition, request[0]):
            pattern = re.compile('|'.join((busy, *outcomes)), re.I)
            initial = status(window, pattern)
            if initial and re.fullmatch(busy, initial[-1], re.I):
                return Notice(initial, pattern, outcomes, scroll)
    return None


class Notice(NamedTuple):
    initial: tuple
    pattern: re.Pattern
    outcomes: tuple
    scroll: bool

    def wait(self, job):
        end = time.monotonic() + horizon.WAIT_SECONDS
        while time.monotonic() < end:
            job.wait()
            now = status(job.window, self.pattern)
            if now == self.initial:
                continue
            if not now or now[:-1] != self.initial[:-1]:
                break
            for label in self.outcomes:
                if now[-1].casefold() != label.casefold():
                    continue
                def verify():
                    job.read()
                    if status(job.window, self.pattern) != now:
                        raise Changed
                verify()
                if self.scroll:
                    job.pilot.act(dict(do='scroll', way='down'), job.window, bound=job.bound, check_direction=verify)
                return label + '.'
            break
        raise Changed


PIECES = dict(king='k', queen='q', rook='r', bishop='b', knight='n', pawn='p')
LABEL = re.compile(r'(?:square )?([a-h][1-8])(?:(?:, | )(white|black) (king|queen|rook|bishop|knight|pawn))?')


class Board(NamedTuple):
    squares: dict
    pieces: str
    moves: tuple
    turn: str
    selected: str
    result: set

    @classmethod
    def read(cls, w, game, *, opening=None):
        from chess_rules import Position, SQUARES
        # A clock appearing above the board can translate the entire panel.
        # Allow this through the initial selection only, with the exact expected
        # position, turn, selection and 64 controls relative to that indicator.
        positions = horizon.board_positions(w) if opening else game.positions
        if (not horizon.current_rows(w) or horizon.target(w) != game.where or getattr(w, 'ocr', '')
                or getattr(w, 'blind', False) or len(positions) != 1):
            raise Changed
        at = next(iter(positions))
        squares, pieces = {}, {}
        for row in w.body:
            if row.get('role') != 'Button' or not (match := LABEL.fullmatch((row.get('label') or '').strip().lower())):
                continue
            square, color, kind = match.groups()
            if (square in squares or row.get('is_password') or row.get('seen') or row.get('selected') or row.get('url')
                    or not row.get('at') or w.rows.get(row.get('id')) != row):
                raise Changed
            squares[square] = row['id'], tuple(row['at'])
            if color:
                pieces[square] = PIECES[kind].upper() if color == 'white' else PIECES[kind]
        if len(squares) != 64:
            raise Changed
        # Reject duplicate, shifted, overlapping or detached controls, including a move list posing as a board.
        xs, ys = {}, {}
        for square, (control, (x, y, right, bottom)) in squares.items():
            if (right <= x or bottom <= y or xs.setdefault(square[0], (x, right)) != (x, right)
                    or ys.setdefault(square[1], (y, bottom)) != (y, bottom)):
                raise Changed
            squares[square] = control, (x-at[0], y-at[1], right-at[2], bottom-at[3])
        for axis in (xs, ys):
            spans = [axis[k] for k in sorted(axis)]
            if spans[0] > spans[-1]:
                spans.reverse()
            if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
                raise Changed
        left, right = min(xs.values())[0], max(xs.values())[1]
        gap = (right-left)/4
        if at[0] >= right or at[2] <= left or not min(ys.values())[0]-gap <= at[1] <= max(ys.values())[1]+gap:
            raise Changed
        lines = horizon.board_text(w)
        visible = list(horizon.positioned_lines(w))
        if [s for s, _ in visible] != lines or any(
                horizon.PREVIOUS_GAME.fullmatch(s) or horizon.OTHER_BOARD.fullmatch(s)
                or horizon.SQUARE_CUE.fullmatch(s) and (not horizon.same_column(at, spot) or abs(at[1]-spot[1]) > gap)
                or (chess_history.NUMBERED.match(s) or chess_history.INDEX.fullmatch(s) or chess_history.CELL.fullmatch(s))
                and not horizon.same_column(at, spot) for s, spot in visible):
            raise Changed
        selected = [cue for line in lines if (cue := horizon.SQUARE_CUE.fullmatch(line))]
        if len(selected) > 1 or selected and not selected[0][0].lower().startswith('selected'):
            raise Changed
        result = horizon.decisions(lines)
        turn = horizon.anchored_turn(w, positions)
        if result:
            if any(map(horizon.current_turn, lines)):
                raise Changed
        elif not (horizon.OUR_TURN.fullmatch(turn) or horizon.OPPONENT.fullmatch(turn)):
            raise Changed
        history = chess_history.history([s for s in lines if not horizon.decisions([s])])
        moves = tuple(san for _, san in horizon.numbered_moves(history)) if history else ()
        placement = ''.join(pieces.get(square, '.') for square in SQUARES) if pieces else ''
        if not moves and (placement != Position().board or any(chess_history.NUMBERED.match(s) or
                                                               chess_history.INDEX.fullmatch(s) for s in lines)):
            raise Changed
        board = cls(squares, placement, moves, turn, selected[0][1].lower() if selected else '', result)
        if positions != game.positions:
            if board != opening:
                raise Changed
            game.positions = positions
        return board

    def agrees(self, pos, white):
        return ((not self.pieces or pos.board == self.pieces)
                and (self.result or bool(horizon.OUR_TURN.fullmatch(self.turn)) == (pos.white == white)))


def start(window, goal, game):
    if (not game or game.start or game.launching or not hasattr(window, 'tap') or not horizon.chess_window(window)
            or not (horizon.bot_game(goal, window) or re.fullmatch(
                r'(?i)(?:please )?(?:play|win|finish) (?:(?:a|the|this|whole|full|entire) )*(?:game of chess|chess(?: game)?) '
                r'(?:against|versus|vs\.?) (?:a |the |this )?(?:bot|computer)(?: as (?:white|black))?[.!]?', goal))):
        return None
    # Leave canvas and other layouts to normal play. Never reuse a proposal
    # across conflicting evidence; the ordinary planner gets a fresh view.
    turn = horizon.anchored_turn(window, game.positions)
    if not (horizon.OUR_TURN.fullmatch(turn) or horizon.OPPONENT.fullmatch(turn)):
        return None
    labels = [label for r in window.body if r.get('role') == 'Button'
              and (label := LABEL.fullmatch((r.get('label') or '').strip().lower()))]
    if len(labels) < 64:
        return None
    # A bare grid can be a puzzle or a resumed game. Without a printed
    # record or named pieces this path has no position; use ordinary play.
    if not any(label[2] for label in labels) and not any(
            chess_history.NUMBERED.match(s) or chess_history.INDEX.fullmatch(s) for s in horizon.board_text(window)):
        return None
    from chess_rules import Position
    board = Board.read(window, game)
    if board.selected or board.result:
        raise Changed
    pos = Position()
    for san in board.moves:
        legal = dict(pos.legal())
        if not (move := pos.resolve(san, legal)):
            raise Changed
        pos = legal[move]
    white = pos.white == bool(horizon.OUR_TURN.fullmatch(board.turn))
    if not board.agrees(pos, white) or game.side and white != (game.side == 'white'):
        raise Changed
    return board, pos, white


RULES = ('Chess advice only. Return exactly one JSON object {"do":"answer","say":"..."} with no other text. '
         'Use legal UCI coordinates, not SAN. Try to win. Never request a tool or action.')
UCI = r'[a-h][1-8][a-h][1-8]q?'


def proposal(value, streamed, branches):
    """Expand only the model's conditional choices. Never execute a model step."""
    answer = chess_history.answer_text(value, streamed)
    if not answer:
        return {}
    if '' in branches:
        if re.fullmatch(r'[1-9][0-9]{0,2}', answer):
            choices = branches['']
            return {'': choices[int(answer)-1]} if int(answer) <= len(choices) else {}
        return {'': answer} if answer in branches[''] and re.fullmatch(UCI, answer) else {}
    specific, defaults = {}, []
    for pair in answer.split():
        if re.fullmatch(UCI, pair):
            defaults.append(pair)
        elif re.fullmatch(f'{UCI}:{UCI}', pair):
            opponent, ours = pair.split(':')
            if opponent in specific and specific[opponent] != ours:
                return {}
            specific[opponent] = ours
        else:
            return {}
    chosen = {}
    for key, choices in branches.items():
        for move in ([specific[key], *defaults] if key in specific else defaults):
            if move in choices:
                chosen[key] = move
                break
    return chosen


def offer(board, pos, white):
    def replies(position):
        # Two square presses can request a default queen, not an underpromotion.
        return tuple(m for m, _ in position.legal() if len(m) == 4 or m.endswith('q'))

    layout = '\n'.join(str(i+1) + ' ' + pos.board[i*8:i*8+8] for i in range(7, -1, -1))
    prompt = (f"Play {'White' if white else 'Black'}. Moves from start: {' '.join(board.moves) or 'none'}.\n"
              f"Actual board (uppercase White):\n{layout}\n  abcdefgh\n")
    if white == pos.white:
        legal = replies(pos)
        numbered = ' '.join(f'{i}:{move}' for i, move in enumerate(legal, 1))
        return prompt + 'Pick one legal move now. Put only its list number as a string in say. Legal: ' + numbered, {'': legal}
    branches = {move: replies(after) for move, after in pos.legal()}
    # A short ranked list covers quiet branches. Overrides cover likely captures and checks.
    choices = sorted(set().union(*branches.values()))
    prompt += ('Opponent to play. Possible opponent moves: ' + ' '.join(branches) +
               '\nPossible replies across all branches: ' + ' '.join(choices) +
               '\nPrepare a compact reply plan. In say put FIVE bare reply moves in preference order (first legal wins), '
               'then THREE opponentUCI:replyUCI overrides for likely moves. Space separated. '
               'Exactly eight tokens total, no explanations. Only the JSON.')
    return prompt, branches


class Job:
    def __init__(self, pilot, desktop, live):
        self.pilot, self.window, self.desktop = pilot, pilot.window, desktop
        self.live, self.bound = live, horizon.target(self.window)
        self.calls = self.confirmed = 0
        self.pointer = getattr(pilot.activity, 'pointer', 0)

    def check(self):
        p = self.pilot
        p.check()
        if (p.said_more() or self.live and self.live.hints[0] or horizon.target(self.window) != self.bound
                or p.activity and (not p.activity.ready or p.activity.mark(self.bound[0])[0]
                                   or getattr(p.activity, 'pointer', 0) != self.pointer)):
            raise Halt()

    def check_focus(self):
        self.check()
        if self.desktop and (not (current := self.desktop.current()) or horizon.target(current)[:2] != self.bound[:2]):
            raise Halt()
        self.check()

    def read(self):
        self.check()
        self.window.read()
        self.check_focus()
        if not horizon.current_rows(self.window):
            raise Changed

    def wait(self):
        screenpower.resting()
        fresh.wait_for_change(self.window, self.check, seconds=.25)
        self.read()

    def ask(self, prompt, branches):
        if not any(branches.values()):
            raise Changed
        self.check()
        lines = self.pilot.lines = queue.Queue()
        lines.advice, lines.plan_rules = True, RULES
        self.pilot.sheet = None
        self.calls += 1
        threading.Thread(target=self.pilot.think, args=(RULES + '\n' + prompt, lines), daemon=True).start()
        end = time.monotonic() + 30
        try:
            while time.monotonic() < end:
                self.check()
                try:
                    kind, value = lines.get(timeout=.02)
                except queue.Empty:
                    continue
                if kind == 'advice' and not getattr(self.pilot.brain, 'dropped', False):
                    return proposal(*value, branches)
                break
        finally:
            self.pilot.drop()
        raise Changed

    def play(self, game, board, pos, white):
        while True:
            prompt, branches = offer(board, pos, white)
            prepared = self.ask(prompt, branches)
            self.read()
            if white == pos.white and not prepared:
                # Repeating the same question can reproduce the same prose.
                # Offer only the legal coordinates this time, never scrape a
                # move from the explanation or let the model operate the UI.
                if Board.read(self.window, game) != board:
                    raise Changed
                retry = (f"Play {'White' if white else 'Black'}. Moves from start: {' '.join(board.moves) or 'none'}.\n"
                         "Pick one legal move from this list: " + ' '.join(branches['']) +
                         '\nThe previous answer was unreadable. Put just the chosen four or five characters in say.'
                         ' No analysis. Return only the JSON object.')
                prepared = self.ask(retry, branches)
                self.read()
            if white != pos.white:
                before = board
                end = time.monotonic() + 90
                while (board := Board.read(self.window, game)) == before:
                    if time.monotonic() >= end:
                        raise Changed
                    self.wait()
                if board.result and board == before._replace(result=board.result, turn=''):
                    return
                pos, key = self.advance(before, board, pos, white)
                if board.result:
                    return
                if key not in prepared:
                    # A valid but unforeseen reply: discard the entire batch.
                    continue
            else:
                key = ''
            move = prepared.get(key)
            if not move:
                raise Changed
            self.press(game, board, move[:2])
            expected = board._replace(selected=move[:2])
            selection = self.changed_board(game, board, opening=expected if len(self.pilot.steps) == 1 else None)
            if selection != expected:
                raise Changed
            self.press(game, selection, move[2:4])
            after = self.changed_board(game, selection)
            pos, _ = self.advance(board, after, pos, white, expected=move)
            game.advance(self.window, True, True)
            self.confirmed = len(self.pilot.steps)
            if after.result:
                return
            board = after

    def changed_board(self, game, before, opening=None):
        end = time.monotonic() + 1
        self.read()
        while (after := Board.read(self.window, game, opening=opening)) == before:
            if time.monotonic() >= end:
                raise Changed
            self.wait()
        return after

    @staticmethod
    def advance(before, after, pos, white, expected=None):
        # An instant bot can append a reply before the first post-press read.
        n = len(before.moves)
        if (before.squares != after.squares or after.selected or after.moves[:n] != before.moves
                or not 1 <= len(after.moves) - n <= (2 if expected else 1)
                or bool(before.pieces) != bool(after.pieces)):
            raise Changed
        for i in range(n, len(after.moves)):
            legal = dict(pos.legal())
            move = pos.resolve(after.moves[i], legal)
            if not move or i == n and expected and move != expected:
                raise Changed
            pos = legal[move]
        if not after.agrees(pos, white):
            raise Changed
        return pos, move

    def press(self, game, board, square):
        i = board.squares[square][0]
        def ready(step):
            self.check()
            opening = board if not self.pilot.steps else None
            if (step.get('id') != i or Board.read(self.window, game, opening=opening) != board
                    or self.window.rows[i].get('enabled') is False):
                raise Changed
            return True

        def verify(step):
            self.read()
            ready(step)
            if game.displaced(self.window):
                raise Changed
            return self.window.rows[i]

        self.check()
        self.pilot.act(dict(do='click', id=i), self.window, bound=self.bound, before_press=verify, pair_ready=ready)
        game.square(square)
