"""A limit for the chess game counts in its short form too: "20 min" is as much of a limit as "20 minutes"."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import chess_game  # noqa: E402


@pytest.mark.parametrize("line", ["play chess for no more than 20 min", "play chess for 20 mins", "play chess for half an hr", "play chess for 2 hrs", "play chess for 90 secs", "play chess for 30 sec",
                                  "play chess for 3 plies", "play chess for one ply", "play chess for no more than 20 minutes", "play chess for an hour", "play chess for ten moves"])
def test_a_limit_is_no_whole_game(line):
    assert not chess_game.requested(line)


@pytest.mark.parametrize("line", ["play chess", "play chess at a 10 minute time control", "play chess at a 10 min time control", "play chess at 10-min time controls", "play a game of chess for me"])
def test_a_whole_game_stays_one(line):
    assert chess_game.requested(line)
