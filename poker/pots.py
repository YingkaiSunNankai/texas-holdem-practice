"""边池计算。

采用标准分层法：
1. 把所有玩家的总投入按不同金额分层；
2. 每一层形成一个小底池，只有未弃牌且投入达到该层的玩家有资格争夺；
3. 弃牌玩家已经投入的筹码仍留在对应底池中（死钱）。

某位玩家投入多于其他所有人时，多出的部分会自然形成一个只有他能争夺的
边池，摊牌时退回给他；这等价于"退回未被跟注的下注"。
"""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence


@dataclass(frozen=True)
class SidePot:
    amount: int
    eligible: tuple[int, ...]


def build_side_pots(
    contributions: Sequence[int],
    folded: Sequence[bool],
) -> list[SidePot]:
    if len(contributions) != len(folded):
        raise ValueError("投入和弃牌状态长度不一致")
    if any(c < 0 for c in contributions):
        raise ValueError("投入不能为负数")

    levels = sorted({c for c in contributions if c > 0})
    pots: list[SidePot] = []
    previous = 0

    for level in levels:
        amount = 0
        eligible: list[int] = []
        for index, contribution in enumerate(contributions):
            part = max(0, min(contribution, level) - previous)
            amount += part
            if not folded[index] and contribution >= level:
                eligible.append(index)

        if amount <= 0:
            continue

        if not eligible:
            # 极端情况下，这一层全部由已弃牌玩家贡献。把死钱并入上一个
            # 有资格者的底池；若没有上一个底池，则保留给仍在牌局中的第一人。
            if pots:
                previous_pot = pots[-1]
                pots[-1] = SidePot(previous_pot.amount + amount, previous_pot.eligible)
            else:
                alive = [i for i, is_folded in enumerate(folded) if not is_folded]
                if alive:
                    pots.append(SidePot(amount, (alive[0],)))
                # 若所有人均已弃牌，调用方应把它当死钱处理；正常牌局不会出现。
        else:
            pots.append(SidePot(amount, tuple(eligible)))
        previous = level

    return pots
