"""扑克牌与牌堆。"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable, Sequence


SUITS = ("♠", "♥", "♦", "♣")
SUIT_NAMES = ("黑桃", "红桃", "方块", "梅花")
RANK_LABELS = {
    2: "2",
    3: "3",
    4: "4",
    5: "5",
    6: "6",
    7: "7",
    8: "8",
    9: "9",
    10: "10",
    11: "J",
    12: "Q",
    13: "K",
    14: "A",
}
RANK_NAMES = {
    11: "J",
    12: "Q",
    13: "K",
    14: "A",
}


@dataclass(frozen=True, order=True)
class Card:
    """rank: 2-14（A=14），suit: 0-3（♠♥♦♣）。"""

    rank: int
    suit: int

    def __post_init__(self) -> None:
        if not 2 <= self.rank <= 14:
            raise ValueError(f"非法点数: {self.rank}")
        if not 0 <= self.suit <= 3:
            raise ValueError(f"非法花色: {self.suit}")

    @property
    def label(self) -> str:
        return f"{RANK_LABELS[self.rank]}{SUITS[self.suit]}"

    @property
    def is_red(self) -> bool:
        return self.suit in (1, 2)

    def __str__(self) -> str:
        return self.label


def full_deck() -> list[Card]:
    return [Card(rank, suit) for suit in range(4) for rank in range(2, 15)]


class Deck:
    """可注入随机数生成器的牌堆，方便测试复现。"""

    def __init__(
        self,
        cards: Sequence[Card] | None = None,
        rng: random.Random | None = None,
        shuffle: bool = True,
    ) -> None:
        self._cards = list(cards) if cards is not None else full_deck()
        self._rng = rng or random.Random()
        if shuffle:
            self._rng.shuffle(self._cards)

    def draw(self, count: int = 1) -> list[Card]:
        if count < 0:
            raise ValueError("抽牌数量不能为负数")
        if count > len(self._cards):
            raise ValueError("牌堆剩余牌不足")
        drawn = self._cards[:count]
        del self._cards[:count]
        return drawn

    def __len__(self) -> int:
        return len(self._cards)

    @property
    def remaining(self) -> tuple[Card, ...]:
        return tuple(self._cards)


def cards_text(cards: Iterable[Card]) -> str:
    return " ".join(card.label for card in cards)
