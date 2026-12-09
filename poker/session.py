"""一局游戏的控制器：玩家、庄家轮转、手牌、盲注升级和终局判断。

界面层只和 GameSession 交互；规则细节全部由 engine.Hand 负责。
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Callable

from .ai import AIContext, AIDecision
from .blinds import BlindIncreaseEvent, BlindManager
from .config import GameSettings
from .engine import Hand, IllegalAction, Player


@dataclass
class GameSession:
    settings: GameSettings
    seed: int | None = None

    def __post_init__(self) -> None:
        self.settings.validate()
        self.rng = random.Random(self.seed)
        self.clock: Callable[[], float] = time.monotonic
        self.players: list[Player] = [
            Player(seat=0, name="你", is_human=True, stack=self.settings.starting_stack)
        ]
        for index in range(1, self.settings.ai_players + 1):
            self.players.append(
                Player(
                    seat=index,
                    name=f"电脑 {index}",
                    is_human=False,
                    stack=self.settings.starting_stack,
                )
            )
        self.blind_manager = BlindManager(
            small_blind=self.settings.small_blind,
            big_blind=self.settings.big_blind,
            enabled=self.settings.enable_blind_increase,
            mode=self.settings.blind_mode,
            minutes_per_level=self.settings.minutes_per_level,
            hands_per_level=self.settings.hands_per_level,
            increase_kind=self.settings.increase_kind,
            multiplier=self.settings.blind_multiplier,
            add_small_blind=self.settings.add_small_blind,
            add_big_blind=self.settings.add_big_blind,
            clock=self.clock,
        )
        self.hand: Hand | None = None
        self.hand_number = 0
        self.button_seat = -1
        self.started = False
        self.game_over = False
        self.game_over_title = ""
        self.game_over_reason = ""
        self.blind_events: list[BlindIncreaseEvent] = []
        self._hand_finalized = False
        self._paused = False

    # ------------------------------------------------------------------ 生命周期
    def begin(self, now: float | None = None) -> None:
        if self.started:
            return
        self.started = True
        self.blind_manager.start(now)
        self._start_new_hand(now)

    def pause(self, now: float | None = None) -> None:
        if self._paused:
            return
        self._paused = True
        self.blind_manager.pause(now)

    def resume(self, now: float | None = None) -> None:
        if not self._paused:
            return
        self._paused = False
        if not self.game_over:
            self.blind_manager.resume(now)

    @property
    def paused(self) -> bool:
        return self._paused

    def _start_new_hand(self, now: float | None = None) -> None:
        if self.game_over:
            return
        events = self.blind_manager.check_time_between_hands(now)
        self._record_blind_events(events)

        eligible = [p for p in self.players if p.stack > 0]
        if len(eligible) < 2:
            self._set_game_over("牌桌上不足两名有筹码的玩家。")
            return

        if self.button_seat < 0:
            self.button_seat = self.rng.choice(eligible).seat
        else:
            n = len(self.players)
            next_button = None
            for offset in range(1, n + 1):
                candidate = (self.button_seat + offset) % n
                if self.players[candidate].stack > 0:
                    next_button = candidate
                    break
            if next_button is None:
                next_button = eligible[0].seat
            self.button_seat = next_button

        self.hand = Hand(
            players=self.players,
            button_seat=self.button_seat,
            small_blind=self.blind_manager.small_blind,
            big_blind=self.blind_manager.big_blind,
            rng=self.rng,
        )
        self.hand_number += 1
        self._hand_finalized = False

    def finalize_hand(self, now: float | None = None) -> list[BlindIncreaseEvent]:
        if self.hand is None or not self.hand.complete or self._hand_finalized:
            return []
        self._hand_finalized = True
        events = self.blind_manager.on_hand_completed(now)
        self._record_blind_events(events)
        self._check_game_over()
        if self.game_over:
            self.blind_manager.pause(now)
        return events

    def next_hand(self, now: float | None = None) -> bool:
        if self.hand is not None and not self._hand_finalized:
            self.finalize_hand(now)
        if self.game_over:
            return False
        self._start_new_hand(now)
        return True

    def _set_game_over(self, reason: str) -> None:
        self.game_over = True
        self.game_over_reason = reason
        human = self.human
        if human.stack <= 0:
            self.game_over_title = "筹码输光了"
        elif sum(1 for p in self.players if p.stack > 0) == 1:
            self.game_over_title = "你赢下了牌桌"
        else:
            self.game_over_title = "游戏结束"
        self.blind_manager.pause()

    def _check_game_over(self) -> None:
        human = self.human
        if human.stack <= 0:
            self._set_game_over("你的筹码已经输光。")
            return
        alive = [p for p in self.players if p.stack > 0]
        if len(alive) < 2:
            self._set_game_over("牌桌上只剩你一名有筹码的玩家。")

    def _record_blind_events(self, events: list[BlindIncreaseEvent]) -> None:
        if events:
            self.blind_events.extend(events)

    # ------------------------------------------------------------------ 玩家与行动
    @property
    def human(self) -> Player:
        return self.players[0]

    @property
    def current_player(self) -> Player | None:
        if self.hand is None:
            return None
        return self.hand.current_player

    def is_human_turn(self) -> bool:
        player = self.current_player
        return bool(player and player.is_human and not self.hand.complete)  # type: ignore[union-attr]

    def act_fold(self, seat: int) -> None:
        assert self.hand is not None
        self.hand.act_fold(seat)
        self.finalize_hand()

    def act_check_call(self, seat: int) -> None:
        assert self.hand is not None
        self.hand.act_check_call(seat)
        self.finalize_hand()

    def act_raise_to(self, seat: int, amount: int) -> None:
        assert self.hand is not None
        self.hand.act_raise_to(seat, amount)
        self.finalize_hand()

    def act_all_in(self, seat: int) -> None:
        assert self.hand is not None
        self.hand.act_all_in(seat)
        self.finalize_hand()

    # ------------------------------------------------------------------ AI 接口
    def build_ai_context(self, seat: int) -> AIContext:
        if self.hand is None:
            raise RuntimeError("牌局尚未开始")
        player = self.players[seat]
        legal = self.hand.legal_actions()
        opponents = sum(
            1
            for other in self.players
            if other.active and other.seat != seat
        )
        return AIContext(
            hole_cards=tuple(player.hole_cards),
            board=tuple(self.hand.community),
            opponent_count=opponents,
            pot=self.hand.pot_size,
            to_call=min(self.hand.to_call, player.stack),
            stack=player.stack,
            street_bet=player.street_bet,
            current_bet=self.hand.current_bet,
            big_blind=self.hand.big_blind,
            min_raise_to=legal.min_raise_to,
            max_raise_to=legal.max_raise_to,
            can_fold=legal.can_fold,
            can_check=legal.can_check,
            can_call=legal.can_call,
            can_raise=legal.can_raise,
            can_all_in=legal.can_all_in,
        )

    def new_ai_rng(self) -> random.Random:
        return random.Random(self.rng.getrandbits(64))

    def apply_ai_decision(self, seat: int, decision: AIDecision) -> AIDecision:
        if self.hand is None:
            raise RuntimeError("牌局尚未开始")
        if self.hand.current_seat != seat:
            raise IllegalAction("AI 行动时已不是它的回合")
        legal = self.hand.legal_actions()

        try:
            if decision.action == "fold" and legal.can_fold:
                self.act_fold(seat)
            elif decision.action == "check" and legal.can_check:
                self.act_check_call(seat)
            elif decision.action == "call" and legal.can_call:
                self.act_check_call(seat)
            elif decision.action == "raise" and legal.can_raise:
                target = max(legal.min_raise_to, min(decision.amount, legal.max_raise_to))
                self.act_raise_to(seat, target)
            elif decision.action == "all_in" and legal.can_all_in:
                self.act_all_in(seat)
            else:
                self._apply_safe_fallback(seat, legal)
        except IllegalAction:
            # 极端情况下的兜底：绝不因为 AI 决策异常卡住牌局。
            if self.hand.complete or self.hand.current_seat != seat:
                return decision
            legal = self.hand.legal_actions()
            self._apply_safe_fallback(seat, legal)
        return decision

    def _apply_safe_fallback(self, seat: int, legal: object) -> None:
        if getattr(legal, "can_check", False):
            self.act_check_call(seat)
        elif getattr(legal, "can_call", False):
            self.act_check_call(seat)
        elif getattr(legal, "can_fold", False):
            self.act_fold(seat)

    # ------------------------------------------------------------------ 展示信息
    @property
    def small_blind(self) -> int:
        return self.blind_manager.small_blind

    @property
    def big_blind(self) -> int:
        return self.blind_manager.big_blind

    def blind_countdown(self, now: float | None = None) -> str:
        return self.blind_manager.countdown_text(now)

    def alive_players(self) -> list[Player]:
        return [p for p in self.players if p.stack > 0]
