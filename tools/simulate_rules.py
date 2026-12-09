"""随机规则压力测试：检查筹码守恒、牌不重复、底池与边池结算。"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from poker.config import AIConfig, GameSettings  # noqa: E402
from poker.session import GameSession  # noqa: E402


def check_hand(session: GameSession, expected_total: int) -> None:
    hand = session.hand
    assert hand is not None
    cards = list(hand.community)
    for player in session.players:
        if player.in_hand:
            cards.extend(player.hole_cards)
    assert len(cards) == len(set(cards)), "出现重复牌"
    assert len(hand.community) in (0, 3, 4, 5)
    assert all(p.stack >= 0 for p in session.players)
    if hand.complete:
        assert sum(p.stack for p in session.players) == expected_total, "结算后筹码不守恒"
    else:
        assert sum(p.stack for p in session.players) + hand.pot_size == expected_total, "下注中筹码不守恒"
    if hand.complete:
        assert hand.result is not None
        assert sum(hand.result.payouts.values()) == hand.result.total_pot
        assert sum(pot.amount for pot in hand.result.pots) == hand.result.total_pot


def trial(seed: int) -> None:
    rng = random.Random(seed)
    ai_players = rng.randint(1, 7)
    stack = rng.choice([100, 200, 500, 1000, 3000])
    sb = rng.choice([1, 5, 10, 25])
    bb = sb * rng.choice([2, 2, 2, 3])
    settings = GameSettings(
        starting_stack=max(stack, bb * 2),
        ai_players=ai_players,
        small_blind=sb,
        big_blind=bb,
        ai=AIConfig(simulations=1000),
    )
    expected_total = settings.starting_stack * settings.total_players
    session = GameSession(settings, seed=seed * 7919 + 1)
    session.begin()
    for hand_no in range(40):
        hand = session.hand
        assert hand is not None
        steps = 0
        while not hand.complete:
            steps += 1
            assert steps < 500, f"seed={seed} hand={hand_no} 行动死循环"
            player = session.current_player
            assert player is not None and player.can_act
            legal = hand.legal_actions()
            roll = rng.random()
            if roll < 0.08 and legal.can_all_in:
                session.act_all_in(player.seat)
            elif roll < 0.30 and legal.can_raise:
                amount = rng.randint(legal.min_raise_to, legal.max_raise_to)
                session.act_raise_to(player.seat, amount)
            elif legal.can_check:
                session.act_check_call(player.seat)
            elif legal.can_call:
                session.act_check_call(player.seat)
            else:
                session.act_fold(player.seat)
            check_hand(session, expected_total)
        check_hand(session, expected_total)
        if session.game_over:
            break
        session.next_hand()


def main() -> None:
    total_hands = 0
    for seed in range(60):
        trial(seed)
        total_hands += 1
    print(f"ok: {total_hands} trials with up to 40 hands each")


if __name__ == "__main__":
    main()
