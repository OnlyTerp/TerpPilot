"""Chess intent and result checks with no planner or desktop."""
import pytest
from fake import FakeScreen

from terp import chess_game as game


@pytest.mark.parametrize("instruction", [
    "Show me the best move, but don’t play it without asking me first.",
    "Don't play without my permission.",
    "Ask before each move.",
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
    assert game.requested("Play chess until I ask you to stop.")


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
