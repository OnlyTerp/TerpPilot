"""Orthodox chess legality only. No evaluation, opening book or move choice."""
from typing import NamedTuple


SQUARES = tuple(f + r for r in '12345678' for f in 'abcdefgh')
INDEX = {square: i for i, square in enumerate(SQUARES)}
STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT = tuple((a*x, b*y) for x, y in DIAGONAL for a, b in ((1, 2), (2, 1)))


def rays(square, directions):
    for dx, dy in directions:
        x, y = square % 8 + dx, square // 8 + dy
        ray = []
        while 0 <= x < 8 and 0 <= y < 8:
            ray.append(x + 8*y)
            x, y = x + dx, y + dy
        if ray:
            yield tuple(ray)


ROOK = [tuple(rays(i, STRAIGHT)) for i in range(64)]
BISHOP = [tuple(rays(i, DIAGONAL)) for i in range(64)]
JUMPS = [tuple(ray[0] for ray in rays(i, KNIGHT)) for i in range(64)]


def attacked(board, square, white):
    """Would a king of this colour be in check on this square?"""
    if any(board[i] == ('n' if white else 'N') for i in JUMPS[square]):
        return True
    for diagonal, lines in ((True, BISHOP[square]), (False, ROOK[square])):
        for ray in lines:
            for i in ray:
                piece = board[i]
                if piece == '.':
                    continue
                if piece.isupper() != white:
                    kind = piece.lower()
                    if kind == 'q' or kind == ('b' if diagonal else 'r'):
                        return True
                    if i == ray[0] and (kind == 'k' or kind == 'p' and diagonal and (i > square) == white):
                        return True
                break
    return False


class Position(NamedTuple):
    board: str = 'RNBQKBNRPPPPPPPP' + '.' * 32 + 'pppppppprnbqkbnr'
    white: bool = True
    rooks: frozenset = frozenset((0, 7, 56, 63))
    ep: int = -1

    def targets(self, i, kind):
        board, white = self.board, self.white
        if kind == 'p':
            step = 8 if white else -8
            if board[i+step] == '.':
                yield i+step
                if i//8 == (1 if white else 6) and board[i+2*step] == '.':
                    yield i+2*step
            for j in (i+step-1, i+step+1):
                if abs(i%8 - j%8) == 1 and (j == self.ep or board[j] != '.' and board[j].isupper() != white):
                    yield j
            return
        if kind == 'k' and i == (4 if white else 60):
            for rook, direction in ((i-4, -1), (i+3, 1)):
                if (rook in self.rooks and all(board[j] == '.' for j in range(i+direction, rook, direction))
                        and not attacked(board, i, white) and not attacked(board, i+direction, white)):
                    yield i+2*direction
        if kind == 'n':
            for j in JUMPS[i]:
                if board[j] == '.' or board[j].isupper() != white:
                    yield j
            return
        for rays_ in (ROOK[i], BISHOP[i]):
            if kind == 'r' and rays_ is BISHOP[i] or kind == 'b' and rays_ is ROOK[i]:
                continue
            for ray in rays_:
                for j in ray:
                    if board[j] == '.' or board[j].isupper() != white:
                        yield j
                    if board[j] != '.' or kind == 'k':
                        break

    def legal(self):
        king = self.board.index('K' if self.white else 'k')
        for i, piece in enumerate(self.board):
            if piece == '.' or piece.isupper() != self.white:
                continue
            kind = piece.lower()
            for j in self.targets(i, kind):
                cells = list(self.board)
                cells[i], cells[j] = '.', piece
                rights, ep = self.rooks, -1
                if i in rights or j in rights:
                    rights = rights.difference((i, j))
                if kind == 'p':
                    if j == self.ep:
                        cells[j-8 if self.white else j+8] = '.'
                    if abs(i-j) == 16:
                        ep = (i+j)//2
                if kind == 'k':
                    rights = rights.difference((0, 7) if self.white else (56, 63))
                    if abs(i-j) == 2:
                        rook = i+3 if j > i else i-4
                        cells[(i+j)//2], cells[rook] = cells[rook], '.'
                if attacked(cells, j if kind == 'k' else king, self.white):
                    continue
                uci = SQUARES[i] + SQUARES[j]
                if kind == 'p' and j//8 in (0, 7):
                    for promotion in 'qrbn':
                        cells[j] = promotion.upper() if self.white else promotion
                        yield uci + promotion, Position(''.join(cells), not self.white, rights, ep)
                else:
                    yield uci, Position(''.join(cells), not self.white, rights, ep)

    def resolve(self, san, choices):
        """Map a printed move to exactly one legal successor, including captures and disambiguation."""
        if san in ('O-O', 'O-O-O'):
            rank = '1' if self.white else '8'
            key = 'e' + rank + ('g' if san == 'O-O' else 'c') + rank
            return key if key in choices else None
        name, _, promotion = san.partition('=')
        piece = name[0] if name[0].isupper() else 'P'
        hint = name[int(piece != 'P'):-2].rstrip('x')
        dest = name[-2:]
        match = None
        for move in choices:
            if move[2:] != dest + promotion.lower() or hint not in move[:2]:
                continue
            i, j = INDEX[move[:2]], INDEX[dest]
            if self.board[i].upper() != piece or piece == 'K' and abs(i-j) == 2:
                continue
            capture = self.board[j] != '.' or piece == 'P' and j == self.ep
            if capture != ('x' in name) or piece == 'P' and capture and hint != move[0]:
                continue
            if match:
                return None
            match = move
        return match
