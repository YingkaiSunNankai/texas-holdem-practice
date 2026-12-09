import random

from poker.ai import AIContext, decide, kelly_target
from poker.cards import Card
from poker.config import AIConfig
from poker.equity import EquityResult


def make_context(
    *,
    pot: int = 100,
    to_call: int = 0,
    stack: int = 1000,
    street_bet: int = 0,
    current_bet: int = 0,
    can_raise: bool = True,
) -> AIContext:
    return AIContext(
        hole_cards=(Card(14, 0), Card(14, 1)),
        board=(Card(2, 0), Card(7, 1), Card(9, 2)),
        opponent_count=2,
        pot=pot,
        to_call=to_call,
        stack=stack,
        street_bet=street_bet,
        current_bet=current_bet,
        big_blind=10,
        min_raise_to=current_bet + 10,
        max_raise_to=street_bet + stack,
        can_fold=True,
        can_check=to_call == 0,
        can_call=to_call > 0,
        can_raise=can_raise,
        can_all_in=True,
    )


def fixed_equity(value: float):
    def estimator(hole, board, opponents, simulations, rng=None):
        return EquityResult(value, int(value * 100), 0, simulations)

    return estimator


def config_branch(optimal: float, bluff: float, random_: float) -> AIConfig:
    return AIConfig(
        optimal_probability=optimal,
        bluff_probability=bluff,
        random_probability=random_,
    )


def test_default_behavior_probabilities() -> None:
    config = AIConfig()
    assert config.optimal_probability == 0.85
    assert config.bluff_probability == 0.10
    assert config.random_probability == 0.05
    config.validate()


def test_high_equity_raises_with_kelly_and_bb_grid() -> None:
    context = make_context()
    decision = decide(
        context,
        config=config_branch(1, 0, 0),
        rng=random.Random(1),
        equity_estimator=fixed_equity(0.80),
    )
    assert decision.action == "raise"
    assert decision.branch == "最优"
    assert context.min_raise_to <= decision.amount <= context.max_raise_to
    assert decision.amount % 10 == 0


def test_low_equity_folds_facing_bet() -> None:
    context = make_context(pot=100, to_call=50, street_bet=0, current_bet=50)
    decision = decide(
        context,
        config=config_branch(1, 0, 0),
        rng=random.Random(2),
        equity_estimator=fixed_equity(0.10),
    )
    assert decision.action == "fold"


def test_marginal_equity_calls() -> None:
    context = make_context(pot=100, to_call=20, current_bet=20)
    decision = decide(
        context,
        config=config_branch(1, 0, 0),
        rng=random.Random(3),
        equity_estimator=fixed_equity(0.45),
    )
    assert decision.action == "call"


def test_bluff_branch_makes_medium_raise() -> None:
    context = make_context()
    decision = decide(
        context,
        config=config_branch(0, 1, 0),
        rng=random.Random(4),
        equity_estimator=fixed_equity(0.05),
    )
    assert decision.action == "raise"
    assert decision.branch == "诈唬"
    assert decision.amount >= 40
    assert decision.amount <= 100


def test_random_branch_always_legal() -> None:
    context = make_context()
    for index in range(50):
        decision = decide(
            context,
            config=config_branch(0, 0, 1),
            rng=random.Random(index),
            equity_estimator=fixed_equity(0.4),
        )
        assert decision.action in {"fold", "check", "call", "raise", "all_in"}
        if decision.action == "raise":
            assert context.min_raise_to <= decision.amount <= context.max_raise_to


def test_kelly_never_returns_illegal_target() -> None:
    context = make_context(
        pot=40,
        to_call=100,
        stack=80,
        street_bet=20,
        current_bet=100,
    )
    target = kelly_target(context, AIConfig(), 0.9)
    if target is not None:
        assert context.min_raise_to <= target <= context.max_raise_to
