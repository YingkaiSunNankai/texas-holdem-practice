"""德州扑克规则引擎。

设计目标：
* 不依赖 Pygame，可单独测试；
* 显式维护下注轮、最小加注、全下和边池；
* 对"短码全下不重开加注"这类细节做标准处理；
* 输出足够的事件日志，让界面层只负责显示。

实现说明 / 简化点：
* 不在每条街发公共牌前"烧牌"，因为烧牌不影响概率和结果；
* 奇数筹码按庄家左手第一位赢家开始依次分配；
* 每次短码全下不足一个最小加注时，已经行动过的玩家只能跟注或弃牌，
  不会重新获得加注权（与标准无限注规则一致）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import IntEnum
from collections.abc import Sequence

from .cards import Card, Deck, cards_text
from .evaluator import Score, describe_score, evaluate
from .pots import SidePot, build_side_pots


class Street(IntEnum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3
    SHOWDOWN = 4


STREET_NAMES = {
    Street.PREFLOP: "翻牌前",
    Street.FLOP: "翻牌",
    Street.TURN: "转牌",
    Street.RIVER: "河牌",
    Street.SHOWDOWN: "摊牌",
}


class IllegalAction(ValueError):
    """玩家尝试了当前不合法的动作。"""


@dataclass
class Player:
    seat: int
    name: str
    is_human: bool
    stack: int

    hole_cards: list[Card] = field(default_factory=list)
    in_hand: bool = False
    folded: bool = False
    all_in: bool = False

    street_bet: int = 0
    total_bet: int = 0
    has_acted: bool = False
    can_raise: bool = True
    last_action: str = ""

    @property
    def active(self) -> bool:
        return self.in_hand and not self.folded

    @property
    def can_act(self) -> bool:
        return self.active and not self.all_in and self.stack > 0

    @property
    def is_busted(self) -> bool:
        return self.stack <= 0 and not self.in_hand

    def reset_for_hand(self, in_hand: bool) -> None:
        self.hole_cards = []
        self.in_hand = in_hand
        self.folded = not in_hand
        self.all_in = False
        self.street_bet = 0
        self.total_bet = 0
        self.has_acted = False
        self.can_raise = True
        self.last_action = ""


@dataclass(frozen=True)
class LegalActions:
    can_fold: bool
    can_check: bool
    can_call: bool
    call_amount: int
    can_raise: bool
    min_raise_to: int
    max_raise_to: int
    can_all_in: bool
    all_in_to: int


@dataclass(frozen=True)
class PotResult:
    amount: int
    eligible: tuple[int, ...]
    winners: tuple[int, ...]
    best_score: Score | None = None
    hand_name: str = ""


@dataclass
class HandResult:
    reason: str
    showdown: bool
    total_pot: int
    payouts: dict[int, int]
    pots: list[PotResult]
    winners: list[int]
    hand_names: dict[int, str]


class Hand:
    """一手牌。持有 Player 对象引用，因此筹码变化会直接反映到持久牌桌。"""

    def __init__(
        self,
        players: Sequence[Player],
        button_seat: int,
        small_blind: int,
        big_blind: int,
        rng: random.Random | None = None,
        deck: Sequence[Card] | None = None,
        shuffle: bool = True,
    ) -> None:
        if not 2 <= len(players) <= 8:
            raise ValueError("牌桌人数必须在 2 到 8 人之间")
        if small_blind < 1 or big_blind < 1 or small_blind > big_blind:
            raise ValueError("盲注参数不合法")

        self.players = list(players)
        self.rng = rng or random.Random()
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.button_seat = button_seat

        self.participant_seats = [p.seat for p in self.players if p.stack > 0]
        if len(self.participant_seats) < 2:
            raise ValueError("至少需要两名有筹码的玩家")
        if button_seat not in self.participant_seats:
            raise ValueError("庄家位置必须是本手有筹码的玩家")

        for player in self.players:
            player.reset_for_hand(player.stack > 0)

        self.deck = Deck(cards=deck, rng=self.rng, shuffle=shuffle)
        self.community: list[Card] = []
        self.street = Street.PREFLOP
        self.current_bet = 0
        self.min_raise_increment = self.big_blind
        self.current_seat: int | None = None
        self.complete = False
        self.result: HandResult | None = None
        self.log: list[str] = []

        self._assign_blinds()
        self._deal_hole_cards()
        self._start_preflop()

    # ------------------------------------------------------------------ 初始化
    def _next_seat_with_chips(self, seat: int) -> int:
        n = len(self.players)
        for offset in range(1, n + 1):
            candidate = (seat + offset) % n
            if self.players[candidate].stack > 0:
                return candidate
        raise RuntimeError("没有其他有筹码的玩家")

    def _assign_blinds(self) -> None:
        if len(self.participant_seats) == 2:
            self.sb_seat = self.button_seat
            self.bb_seat = self._next_seat_with_chips(self.button_seat)
        else:
            self.sb_seat = self._next_seat_with_chips(self.button_seat)
            self.bb_seat = self._next_seat_with_chips(self.sb_seat)

        self._post_blind(self.players[self.sb_seat], self.small_blind, "小盲")
        self._post_blind(self.players[self.bb_seat], self.big_blind, "大盲")
        # 大盲即使短码全下，名义大盲仍然是当前的完整下注额。
        self.current_bet = self.big_blind
        self.min_raise_increment = self.big_blind

    def _post_blind(self, player: Player, amount: int, label: str) -> None:
        paid = self._commit(player, amount)
        suffix = "（全下）" if player.all_in else ""
        player.last_action = f"{label} {paid}{suffix}"
        self.log.append(f"{player.name} 下{label} {paid}{suffix}")

    def _deal_hole_cards(self) -> None:
        for _round in range(2):
            for seat in self.participant_seats:
                self.players[seat].hole_cards.append(self.deck.draw(1)[0])

    def _start_preflop(self) -> None:
        self.street = Street.PREFLOP
        if len(self.participant_seats) == 2:
            start = self.sb_seat
        else:
            start = self._next_seat_with_chips(self.bb_seat)

        actor = self._find_initial_actor(start)
        if actor is None:
            self._end_betting_round()
        else:
            self.current_seat = actor

    # ------------------------------------------------------------------ 查询
    @property
    def current_player(self) -> Player | None:
        if self.complete or self.current_seat is None:
            return None
        return self.players[self.current_seat]

    @property
    def pot_size(self) -> int:
        return sum(player.total_bet for player in self.players)

    @property
    def active_players(self) -> list[Player]:
        return [p for p in self.players if p.active]

    @property
    def actors(self) -> list[Player]:
        return [p for p in self.players if p.can_act]

    @property
    def to_call(self) -> int:
        player = self.current_player
        if player is None:
            return 0
        return max(0, self.current_bet - player.street_bet)

    def legal_actions(self) -> LegalActions:
        player = self.current_player
        if player is None:
            raise IllegalAction("当前没有玩家需要行动")
        to_call = max(0, self.current_bet - player.street_bet)
        max_to = player.street_bet + player.stack
        min_raise_to = self.current_bet + self.min_raise_increment

        normal_raise = (
            player.can_raise
            and max_to > self.current_bet
            and max_to >= min_raise_to
        )
        all_in_legal = player.stack > 0 and (
            max_to <= self.current_bet or player.can_raise
        )
        return LegalActions(
            can_fold=True,
            can_check=to_call == 0,
            can_call=to_call > 0,
            call_amount=min(to_call, player.stack),
            can_raise=normal_raise,
            min_raise_to=min_raise_to,
            max_raise_to=max_to,
            can_all_in=all_in_legal,
            all_in_to=max_to,
        )

    # ------------------------------------------------------------------ 行动
    def act_fold(self, seat: int) -> None:
        player = self._require_turn(seat)
        player.folded = True
        player.has_acted = True
        player.last_action = "弃牌"
        self.log.append(f"{player.name} 弃牌")

        if len(self.active_players) == 1:
            self._finish_by_fold()
        else:
            self._advance_after_action()

    def act_check_call(self, seat: int) -> None:
        player = self._require_turn(seat)
        to_call = max(0, self.current_bet - player.street_bet)

        if to_call == 0:
            player.has_acted = True
            player.last_action = "过牌"
            self.log.append(f"{player.name} 过牌")
        else:
            paid = self._commit(player, to_call)
            player.has_acted = True
            if player.all_in:
                player.last_action = f"全下跟注 {paid}"
                self.log.append(f"{player.name} 全下跟注 {paid}")
            else:
                player.last_action = f"跟注 {paid}"
                self.log.append(f"{player.name} 跟注 {paid}")

        self._advance_after_action()

    def act_raise_to(self, seat: int, amount: int) -> None:
        player = self._require_turn(seat)
        if not player.can_raise:
            raise IllegalAction("短码全下后加注权尚未重新开放")
        if player.stack <= 0:
            raise IllegalAction("玩家没有剩余筹码")

        try:
            target = int(amount)
        except (TypeError, ValueError) as exc:
            raise IllegalAction("加注金额必须是整数") from exc

        max_to = player.street_bet + player.stack
        if target <= self.current_bet:
            raise IllegalAction("加注额必须高于当前下注")
        if target > max_to:
            raise IllegalAction("加注额超过玩家筹码")
        min_target = self.current_bet + self.min_raise_increment
        is_all_in = target == max_to
        if target < min_target and not is_all_in:
            raise IllegalAction(f"最小加注到 {min_target}")
        if target < min_target and target <= self.current_bet:
            raise IllegalAction("全下金额不足以加注")

        paid = self._commit(player, target - player.street_bet)
        old_bet = self.current_bet
        self.current_bet = target
        raise_size = target - old_bet
        full_raise = raise_size >= self.min_raise_increment

        if full_raise:
            self.min_raise_increment = raise_size
            for other in self.players:
                if other is player or not other.can_act:
                    continue
                other.has_acted = False
                other.can_raise = True
        else:
            # 短码全下不足最小加注：已经行动过的玩家需要补跟，但不能再加注；
            # 尚未行动的玩家仍保留正常加注权。
            for other in self.players:
                if other is player or not other.can_act:
                    continue
                if other.has_acted:
                    other.has_acted = False
                    other.can_raise = False

        player.has_acted = True
        if player.all_in:
            player.last_action = f"全下 {target}"
            self.log.append(f"{player.name} 全下 {target}")
        else:
            player.last_action = f"加注到 {target}"
            self.log.append(f"{player.name} 加注到 {target}（投入 {paid}）")

        self._advance_after_action()

    def act_all_in(self, seat: int) -> None:
        player = self._require_turn(seat)
        max_to = player.street_bet + player.stack
        if max_to <= self.current_bet:
            self.act_check_call(seat)
            return
        if not player.can_raise:
            raise IllegalAction("短码全下后加注权尚未重新开放")
        self.act_raise_to(seat, max_to)

    # ------------------------------------------------------------------ 流程
    def _require_turn(self, seat: int) -> Player:
        if self.complete:
            raise IllegalAction("本手牌已经结束")
        if self.current_seat is None or seat != self.current_seat:
            raise IllegalAction("还没有轮到该玩家行动")
        player = self.players[seat]
        if not player.can_act:
            raise IllegalAction("该玩家当前不能行动")
        return player

    def _commit(self, player: Player, amount: int) -> int:
        paid = min(max(0, amount), player.stack)
        player.stack -= paid
        player.street_bet += paid
        player.total_bet += paid
        if player.stack == 0:
            player.all_in = True
        return paid

    def _actor_needed(self, player: Player, pending: bool) -> bool:
        if not player.can_act:
            return False
        return (not player.has_acted) or pending

    def _find_initial_actor(self, start_seat: int) -> int | None:
        actors = self.actors
        if not actors:
            return None
        pending = any(p.street_bet < self.current_bet for p in actors)
        if len(actors) <= 1 and not pending:
            return None
        n = len(self.players)
        for offset in range(n):
            seat = (start_seat + offset) % n
            player = self.players[seat]
            if self._actor_needed(player, player.street_bet < self.current_bet):
                return seat
        return None

    def _find_next_actor(self, current_seat: int) -> int | None:
        actors = self.actors
        if not actors:
            return None
        pending = any(p.street_bet < self.current_bet for p in actors)
        if len(actors) <= 1 and not pending:
            return None
        n = len(self.players)
        for offset in range(1, n + 1):
            seat = (current_seat + offset) % n
            player = self.players[seat]
            if self._actor_needed(player, player.street_bet < self.current_bet):
                return seat
        return None

    def _advance_after_action(self) -> None:
        if len(self.active_players) == 1:
            self._finish_by_fold()
            return
        next_seat = self._find_next_actor(self.current_seat or 0)
        if next_seat is None:
            self.current_seat = None
            self._end_betting_round()
        else:
            self.current_seat = next_seat

    def _end_betting_round(self) -> None:
        while True:
            if len(self.active_players) == 1:
                self._finish_by_fold()
                return
            if self.street == Street.RIVER:
                self._showdown()
                return

            self.street = Street(int(self.street) + 1)
            self._begin_street()
            # 全下时可能所有玩家都没有筹码，不能再要求"有筹码的下一家"。
            # 从庄家左手第一席开始扫描，具体能否行动由 _find_initial_actor 判断。
            start = (self.button_seat + 1) % len(self.players)
            actor = self._find_initial_actor(start)
            if actor is not None:
                self.current_seat = actor
                return
            # 无人还能行动（例如全下），继续发完剩余公共牌。

    def _begin_street(self) -> None:
        self.current_bet = 0
        self.min_raise_increment = self.big_blind
        self.current_seat = None
        for player in self.players:
            player.street_bet = 0
            player.has_acted = False
            player.can_raise = True
            player.last_action = ""

        if self.street == Street.FLOP:
            self.community.extend(self.deck.draw(3))
        else:
            self.community.extend(self.deck.draw(1))
        name = STREET_NAMES[self.street]
        self.log.append(f"{name}：{cards_text(self.community)}")

    def _finish_by_fold(self) -> None:
        winners = self.active_players
        if not winners:
            raise RuntimeError("没有剩余玩家")
        winner = winners[0]
        amount = self.pot_size
        winner.stack += amount
        pot = PotResult(
            amount=amount,
            eligible=(winner.seat,),
            winners=(winner.seat,),
            hand_name="",
        )
        self.result = HandResult(
            reason="其他玩家弃牌",
            showdown=False,
            total_pot=amount,
            payouts={winner.seat: amount},
            pots=[pot],
            winners=[winner.seat],
            hand_names={},
        )
        self.complete = True
        self.current_seat = None
        self.log.append(f"{winner.name} 赢得底池 {amount}（其他玩家弃牌）")

    def _showdown(self) -> None:
        self.street = Street.SHOWDOWN
        self.current_seat = None
        contributions = [p.total_bet for p in self.players]
        folded = [not p.active for p in self.players]
        side_pots = build_side_pots(contributions, folded)
        if not side_pots:
            raise RuntimeError("摊牌时底池为空")

        scores: dict[int, Score] = {}
        hand_names: dict[int, str] = {}
        for player in self.active_players:
            if len(player.hole_cards) + len(self.community) < 5:
                raise RuntimeError("摊牌时公共牌不足")
            score = evaluate(tuple(player.hole_cards) + tuple(self.community))
            scores[player.seat] = score
            hand_names[player.seat] = describe_score(score)

        payouts: dict[int, int] = {}
        pot_results: list[PotResult] = []
        all_winners: list[int] = []
        n = len(self.players)

        for side_pot in side_pots:
            cands = [seat for seat in side_pot.eligible if seat in scores]
            if not cands:
                # 理论上不会出现；把钱给当前还在牌局中的第一位玩家以保证筹码守恒。
                alive = [p.seat for p in self.active_players]
                cands = alive[:1]
            best = max(scores[seat] for seat in cands)
            winners = [seat for seat in cands if scores[seat] == best]
            winners.sort(key=lambda seat: ((seat - self.button_seat) % n) or n)

            share, remainder = divmod(side_pot.amount, len(winners))
            for index, seat in enumerate(winners):
                payout = share + (1 if index < remainder else 0)
                payouts[seat] = payouts.get(seat, 0) + payout
                self.players[seat].stack += payout
            for seat in winners:
                if seat not in all_winners:
                    all_winners.append(seat)

            pot_results.append(
                PotResult(
                    amount=side_pot.amount,
                    eligible=side_pot.eligible,
                    winners=tuple(winners),
                    best_score=best,
                    hand_name=hand_names.get(winners[0], ""),
                )
            )
            winner_names = "、".join(self.players[s].name for s in winners)
            self.log.append(
                f"{winner_names} 赢得 {side_pot.amount}（{hand_names.get(winners[0], '')}）"
            )

        self.result = HandResult(
            reason="摊牌",
            showdown=True,
            total_pot=sum(contributions),
            payouts=payouts,
            pots=pot_results,
            winners=all_winners,
            hand_names=hand_names,
        )
        self.complete = True
        self.current_seat = None
