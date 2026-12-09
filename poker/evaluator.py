"""德州扑克牌力评估（5 到 7 张牌直接评估）。

返回的 score 是一个可比较的 tuple：
    (牌型等级, 关键点数..., 踢脚...)
牌型等级：
    8 同花顺 / 7 四条 / 6 葫芦 / 5 同花 / 4 顺子
    3 三条 / 2 两对 / 1 一对 / 0 高牌

直接评估 7 张牌比枚举 21 种 5 张组合快很多，蒙特卡洛模拟时更实用。
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Tuple

from .cards import Card, RANK_LABELS


Score = Tuple[int, ...]

CATEGORY_NAMES = (
    "高牌",
    "一对",
    "两对",
    "三条",
    "顺子",
    "同花",
    "葫芦",
    "四条",
    "同花顺",
)


def _straight_high(ranks: set[int] | list[int]) -> int:
    """返回顺子的最高点数；A2345 的 A 按 1 计算，返回 5。"""
    rank_set = set(ranks)
    # 先检查普通顺子，保证 A2345 不会盖过 6 高顺子
    for high in range(14, 5, -1):
        if all((high - i) in rank_set for i in range(5)):
            return high
    if {14, 2, 3, 4, 5}.issubset(rank_set):
        return 5
    return 0


def evaluate(cards: Sequence[Card]) -> Score:
    """评估 5、6 或 7 张牌，返回可比较的牌力元组。"""
    n = len(cards)
    if n < 5 or n > 7:
        raise ValueError("只能评估 5 到 7 张牌")

    rank_count = [0] * 15
    suit_ranks: list[list[int]] = [[] for _ in range(4)]
    all_ranks: list[int] = []
    for card in cards:
        rank_count[card.rank] += 1
        suit_ranks[card.suit].append(card.rank)
        all_ranks.append(card.rank)

    # 同花与同花顺
    flush_suit = -1
    for suit in range(4):
        if len(suit_ranks[suit]) >= 5:
            flush_suit = suit
            sf_high = _straight_high(suit_ranks[suit])
            if sf_high:
                return (8, sf_high)

    quads = [r for r in range(14, 1, -1) if rank_count[r] == 4]
    trips = [r for r in range(14, 1, -1) if rank_count[r] == 3]
    pairs = [r for r in range(14, 1, -1) if rank_count[r] == 2]

    if quads:
        quad = quads[0]
        kicker = max(r for r in all_ranks if r != quad)
        return (7, quad, kicker)

    # 葫芦：三条 + 另一个三条/对子
    if trips:
        trip = trips[0]
        pair_candidates = [r for r in range(14, 1, -1) if rank_count[r] >= 2 and r != trip]
        if pair_candidates:
            return (6, trip, pair_candidates[0])

    if flush_suit >= 0:
        top_five = sorted(suit_ranks[flush_suit], reverse=True)[:5]
        return (5, *top_five)

    straight = _straight_high(all_ranks)
    if straight:
        return (4, straight)

    if trips:
        trip = trips[0]
        kickers = [r for r in range(14, 1, -1) if r != trip][:2]
        return (3, trip, *kickers)

    if len(pairs) >= 2:
        high_pair, low_pair = pairs[0], pairs[1]
        kicker = max(r for r in all_ranks if r not in (high_pair, low_pair))
        return (2, high_pair, low_pair, kicker)

    if pairs:
        pair = pairs[0]
        kickers = [r for r in range(14, 1, -1) if r != pair][:3]
        return (1, pair, *kickers)

    top_five = sorted(all_ranks, reverse=True)[:5]
    return (0, *top_five)


def evaluate_five(cards: Sequence[Card]) -> Score:
    """兼容 5 张牌评估的别名。"""
    return evaluate(cards)


def describe_score(score: Score) -> str:
    """把牌力元组变成中文牌型描述。"""
    category = score[0]
    if category == 8:
        return f"同花顺（{RANK_LABELS.get(score[1], score[1])} 高）"
    if category == 7:
        return f"四条 {RANK_LABELS.get(score[1], score[1])}"
    if category == 6:
        return f"葫芦 {RANK_LABELS.get(score[1], score[1])} 带 {RANK_LABELS.get(score[2], score[2])}"
    if category == 5:
        return "同花"
    if category == 4:
        return f"顺子（{RANK_LABELS.get(score[1], score[1])} 高）"
    if category == 3:
        return f"三条 {RANK_LABELS.get(score[1], score[1])}"
    if category == 2:
        return (
            f"两对 {RANK_LABELS.get(score[1], score[1])} & "
            f"{RANK_LABELS.get(score[2], score[2])}"
        )
    if category == 1:
        return f"一对 {RANK_LABELS.get(score[1], score[1])}"
    return "高牌"


def category_name(score: Score) -> str:
    return CATEGORY_NAMES[score[0]]
