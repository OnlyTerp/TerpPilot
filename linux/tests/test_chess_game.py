"""Chess intent and result checks with no planner or desktop."""
import pytest
from fake import FakeScreen, row

from terp import chess_game as game
from terp.core import Rect


@pytest.mark.parametrize("instruction", [
    "Show me the best move, but don’t play it without asking me first.",
    "Don't play without my permission.",
    "Ask before each move.",
    "Ask each turn.",
    "Ask me each turn.",
    "Only move when I say so.",
    "Wait for my approval before playing.",
    "Make your moves once I confirm.",
    "Make your moves once I give the go-ahead.",
    "Wait for me to approve each move.",
    "Show me your best move and play it every turn, then wait for approval.",
    "Make your moves once I give you permission.",
    "On each turn, show me the best move and play it, but ask me first.",
])
def test_owner_must_approve_before_play(instruction):
    goal = "Play a full game of chess. " + instruction
    assert game.requires_approval(goal)
    assert not game.requested(goal)


def test_implicit_game_needs_board_context_for_approval():
    goal = "Don't play it without asking me first."
    assert game.requires_approval(goal, FakeScreen(browser=True, url="https://lichess.org/game"))
    assert not game.requires_approval(goal, FakeScreen(app="Music"))
    assert not game.requires_approval("Ask me about chess.")
    assert not game.requires_approval("Ask me before sending this.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Ask me before playing a song.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Ask each turn.", FakeScreen(app="Maps"))
    assert not game.requires_approval("Only move when I say so.", FakeScreen(app="Slides"))
    assert not game.requires_approval("Move the window when I say so.", FakeScreen(title="Chess"))
    assert not game.requires_approval("Ask me before you turn the volume up.", FakeScreen(title="Chess"))
    assert game.requested("Play chess until I ask you to stop.")


def test_without_asking_depends_on_what_the_owner_permitted():
    goal = "Play a full game of chess without asking me first"
    assert not game.requires_approval(goal)
    assert game.requested(goal + ".")
    assert not game.requested(goal + ", but stop after three moves.")
    assert game.requires_approval(goal + ", but ask me before moving.")
    assert game.requires_approval("Play chess. Don't play it without asking.")
    assert not game.wants_suggestion("Play chess. Don't show me the best move, ask me first.")
    assert not game.wants_suggestion("Play chess. Show me the best move when I return.")


@pytest.mark.parametrize("reply", [
    'e2e4', '{"do":"answer","say":"e2e4 and d2d4"}', '{"do":"answer","say":"e2e2"}',
    '{"do":"answer","say":"e2e9"}', '{"do":"answer","say":"e2e4","id":1}',
    '{"do":"click","do":"answer","say":"e2e4"}', '{"do":"answer","say":"a1b2","say":"e2e4"}',
    '[{"do":"answer","say":"e2e4"}]', '{"do":"answer","say":"e2e4"} trailing',
])
def test_only_one_coordinate_answer(reply):
    assert not game.proposed_move(reply)


@pytest.mark.parametrize("instruction", [
    "On each turn, show me the best move and play it",
    "Show me your best move and play it every turn",
    "Don’t only recommend the best move",
    "Don't just make moves",
    "Make your moves once you’ve checked for threats",
])
def test_recurring_advice_preserves_objective_and_owner_limits(instruction):
    goal = "Play chess and win or draw. " + instruction
    assert game.requested(goal)
    assert not game.best_move_requested(goal)
    assert game.win_shown(goal, "stalemate")
    assert not game.win_shown(goal, "you lost")
    assert not game.win_shown("Play chess and win. " + instruction, "stalemate")
    assert not game.requested(goal + ", but stop after three moves.")
    assert not game.requested(goal + " and pause.")
    assert not game.requested(goal + ". Then wait.")
    assert not game.requested(goal + ", but don’t play it.")
    assert not game.requested(goal + ", but only once.")
    assert not game.requested(goal + ", but just the first three.")


@pytest.mark.parametrize("instruction", [
    "Show me the best move and play it.",
    "On the first turn, show me the best move and play it.",
    "Only recommend the best move.",
    "Just make one move.",
    "Make your moves once you’ve checked for threats or until I return.",
    "Make your moves once you’ve checked for threats when I return.",
])
def test_only_complete_independent_hints_can_be_set_aside(instruction):
    assert not game.requested("Play chess. " + instruction)


def two_games(turn, moves, old_result=""):
    labels = [(190, 100, turn), (190, 130, moves), (1020, 70, "Previous game"),
              (1020, 100, "23. Rxd8+ Kxd8"), (1020, 130, old_result)]
    rows = [row(i, "text", text, frame=Rect(x, y, 160, 20))
            for i, (x, y, text) in enumerate(labels, 1) if text]
    return game.Board(FakeScreen(rows, app="Chess", frame=Rect(0, 0, 1350, 720)), None)


@pytest.mark.parametrize("ours,theirs,old,new", [
    ("White to move", "Black to move", "", "1-0"),
    ("White to move", "Black to move", "1-0", "White won"),
    ("Your turn", "Opponent's turn", "", "1-0"),
])
def test_chess_result_belongs_to_live_panel(ours, theirs, old, new):
    match = game.Match("Play chess as White")
    assert match.read(two_games(ours, "2. Nf3 Nc6", old))[0] == "play"
    match.moved = match.pending = True
    assert [match.read(two_games(theirs, "3. Bb5", new))[0] for _ in range(2)] == ["wait", "wait"]
    assert match.read(two_games(ours, "3. Bb5 a6", new))[0] == "play"
    assert [match.read(two_games("Black resigned", "3. Bb5 a6", new))[0] for _ in range(2)] == ["wait", "done"]


def test_chess_previous_game_does_not_freeze_live_ply_between_polls():
    match = game.Match("Play chess as White")
    assert match.read(two_games("White to move", "2. Nf3 Nc6"))[0] == "play"
    match.moved = match.pending = True
    match.tries = 1
    # A fast opponent replied before the next reading.
    assert match.read(two_games("White to move", "3. Bb5 a6"))[0] == "play"
    assert (match.ply, match.tries, match.pending) == (6, 0, False)
