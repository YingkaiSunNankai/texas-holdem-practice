"""蒙特卡洛胜率估算。"""
from __future__ import annotations

import random
from dataclasses import dataclass
from collections.abc import Sequence

from .cards import Card, full_deck
from .evaluator import evaluate


@dataclass(frozen=True)
class EquityResult:
    equity: float
    wins: int
    ties: int
    simulations: int


def _remaining_deck(known: Sequence[Card]) -> list[Card]:
    known_set = set(known)
    if len(known_set) != len(known):
        raise ValueError("已知牌中存在重复")
    return [card for card in full_deck() if card not in known_set]


def simulate_equity(
    hole_cards: Sequence[Card],
    board: Sequence[Card],
    opponent_count: int,
    simulations: int,
    rng: random.Random | None = None,
) -> EquityResult:
    """用蒙特卡洛模拟计算 Hero 的底池权益。

    平局时按赢家数量均分底池，因此 equity 包含平局份额。
    """
    if len(hole_cards) != 2:
        raise ValueError("起手牌必须是 2 张")
    if len(board) > 5:
        raise ValueError("公共牌不能超过 5 张")
    if opponent_count < 0 or opponent_count > 7:
        raise ValueError("对手数量不合法")
    if simulations < 1:
        raise ValueError("模拟次数必须大于 0")

    if opponent_count == 0:
        return EquityResult(1.0, simulations, 0, simulations)

    rng = rng or random.Random()
    known = tuple(hole_cards) + tuple(board)
    deck = _remaining_deck(known)
    board_need = 5 - len(board)
    draw_count = board_need + opponent_count * 2
    if draw_count > len(deck):
        raise ValueError("剩余牌不足以完成模拟")

    board_prefix = list(board)
    wins = 0
    ties = 0
    equity_share = 0.0

    # 局部变量可以减少内层循环的属性查找开销。
    sample = rng.sample
    eval7 = evaluate
    for _ in range(simulations):
        drawn = sample(deck, draw_count)
        full_board = board_prefix + drawn[:board_need]
        hero_score = eval7(tuple(hole_cards) + tuple(full_board))

        best_score = hero_score
        winners = 1
        offset = board_need
        hero_in_tie = True
        for _opp in range(opponent_count):
            opp_hole = (drawn[offset], drawn[offset + 1])
            offset += 2
            opp_score = eval7(opp_hole + tuple(full_board))
            if opp_score > best_score:
                best_score = opp_score
                winners = 1
                hero_in_tie = False
            elif opp_score == best_score:
                winners += 1
                # 如果之前有对手严格领先，Hero 不在平局中；hero_in_tie 保持 False
        if hero_score == best_score:
            if winners == 1:
                wins += 1
                equity_share += 1.0
            else:
                ties += 1
                if hero_in_tie:
                    equity_share += 1.0 / winners
        # 若 Hero 不是最大牌，equity 不增加。

    return EquityResult(
        equity=equity_share / simulations,
        wins=wins,
        ties=ties,
        simulations=simulations,
    )
