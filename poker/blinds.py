"""盲注升级管理。

计时语义：
* 计时从第一手牌开始时启动；
* 暂停游戏时停止，恢复后继续；
* 计时只在手牌结束时检查是否触发升级，避免一手牌进行到一半改盲注；
* 若同时启用"时间"和"手数"，任一条件先满足即升级，并重置两个条件；
* 升级后的盲注从下一手牌开始生效。
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Literal


BlindMode = Literal["time", "hands", "both"]
IncreaseKind = Literal["multiply", "add"]


@dataclass(frozen=True)
class BlindLevel:
    number: int
    small_blind: int
    big_blind: int


@dataclass(frozen=True)
class BlindIncreaseEvent:
    old_small: int
    old_big: int
    new_small: int
    new_big: int
    reason: str
    level_number: int


class BlindManager:
    def __init__(
        self,
        small_blind: int,
        big_blind: int,
        enabled: bool = False,
        mode: BlindMode = "time",
        minutes_per_level: int = 10,
        hands_per_level: int = 20,
        increase_kind: IncreaseKind = "multiply",
        multiplier: float = 2.0,
        add_small_blind: int = 10,
        add_big_blind: int = 20,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if small_blind < 1 or big_blind < small_blind:
            raise ValueError("盲注参数不合法")
        if mode not in ("time", "hands", "both"):
            raise ValueError("未知的升盲触发方式")
        if increase_kind not in ("multiply", "add"):
            raise ValueError("未知的升盲计算方式")
        if minutes_per_level < 1 or hands_per_level < 1:
            raise ValueError("升盲间隔必须大于 0")
        if increase_kind == "multiply" and multiplier <= 1.0:
            raise ValueError("升盲倍率必须大于 1")
        if increase_kind == "add" and (add_small_blind < 1 or add_big_blind < 1):
            raise ValueError("升盲增量必须大于 0")

        self.enabled = enabled
        self.mode = mode
        self.minutes_per_level = minutes_per_level
        self.hands_per_level = hands_per_level
        self.increase_kind = increase_kind
        self.multiplier = multiplier
        self.add_small_blind = add_small_blind
        self.add_big_blind = add_big_blind
        self.clock = clock

        self._small = small_blind
        self._big = big_blind
        self._level_number = 1
        self._started = False
        self._paused = False
        self._elapsed_before = 0.0
        self._segment_start: float | None = None
        self._hands_completed = 0

    # ------------------------------------------------------------------ 属性
    @property
    def small_blind(self) -> int:
        return self._small

    @property
    def big_blind(self) -> int:
        return self._big

    @property
    def level_number(self) -> int:
        return self._level_number

    @property
    def started(self) -> bool:
        return self._started

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def hands_completed_in_level(self) -> int:
        return self._hands_completed

    @property
    def current_level(self) -> BlindLevel:
        return BlindLevel(self._level_number, self._small, self._big)

    @property
    def interval_seconds(self) -> int:
        return self.minutes_per_level * 60

    # ------------------------------------------------------------------ 时钟
    def start(self, now: float | None = None) -> None:
        """第一手牌开始时调用；重复调用无副作用。"""
        if self._started:
            if self._paused:
                self.resume(now)
            return
        self._started = True
        self._paused = False
        self._elapsed_before = 0.0
        self._segment_start = self.clock() if now is None else now

    def pause(self, now: float | None = None) -> None:
        if not self._started or self._paused:
            return
        now = self.clock() if now is None else now
        if self._segment_start is not None:
            self._elapsed_before += max(0.0, now - self._segment_start)
        self._segment_start = None
        self._paused = True

    def resume(self, now: float | None = None) -> None:
        if not self._started or not self._paused:
            return
        self._paused = False
        self._segment_start = self.clock() if now is None else now

    def elapsed_seconds(self, now: float | None = None) -> float:
        if not self._started:
            return 0.0
        elapsed = self._elapsed_before
        if not self._paused and self._segment_start is not None:
            now = self.clock() if now is None else now
            elapsed += max(0.0, now - self._segment_start)
        return elapsed

    def seconds_until_next(self, now: float | None = None) -> float | None:
        if not self.enabled or self.mode not in ("time", "both") or not self._started:
            return None
        return max(0.0, self.interval_seconds - self.elapsed_seconds(now))

    def hands_until_next(self) -> int | None:
        if not self.enabled or self.mode not in ("hands", "both"):
            return None
        return max(0, self.hands_per_level - self._hands_completed)

    # ------------------------------------------------------------------ 升级
    def preview_next_level(self) -> tuple[int, int]:
        return self._next_blinds()

    def on_hand_completed(self, now: float | None = None) -> list[BlindIncreaseEvent]:
        if not self.enabled:
            return []
        self._hands_completed += 1
        return self._check_increases(now, allow_hand_trigger=True)

    def check_time_between_hands(self, now: float | None = None) -> list[BlindIncreaseEvent]:
        """在开始下一手前调用，处理结果页停留期间跨过的时间阈值。"""
        if not self.enabled:
            return []
        return self._check_increases(now, allow_hand_trigger=False)

    def _check_increases(
        self,
        now: float | None,
        allow_hand_trigger: bool,
    ) -> list[BlindIncreaseEvent]:
        events: list[BlindIncreaseEvent] = []
        # 一次最多升一级，避免结果页长时间停留后瞬间连升很多级。
        time_due = (
            self.mode in ("time", "both")
            and self._started
            and self.elapsed_seconds(now) >= self.interval_seconds
        )
        hands_due = (
            allow_hand_trigger
            and self.mode in ("hands", "both")
            and self._hands_completed >= self.hands_per_level
        )
        if not (time_due or hands_due):
            return events

        if time_due and hands_due:
            reason = "时间和手数"
        elif time_due:
            reason = "时间"
        else:
            reason = "手数"
        events.append(self._increase(now, reason))
        return events

    def _increase(
        self,
        now: float | None,
        reason: str,
    ) -> BlindIncreaseEvent:
        old_small, old_big = self._small, self._big
        new_small, new_big = self._next_blinds()
        self._small, self._big = new_small, new_big
        self._level_number += 1
        self._hands_completed = 0
        # 时间进度重新从当前时刻起算；暂停中则只清空已累计时间。
        if self._started and not self._paused:
            self._segment_start = self.clock() if now is None else now
            self._elapsed_before = 0.0
        else:
            self._elapsed_before = 0.0

        return BlindIncreaseEvent(
            old_small=old_small,
            old_big=old_big,
            new_small=new_small,
            new_big=new_big,
            reason=reason,
            level_number=self._level_number,
        )

    def _next_blinds(self) -> tuple[int, int]:
        if self.increase_kind == "multiply":
            new_small = max(self._small + 1, int(round(self._small * self.multiplier)))
            new_big = max(new_small, int(round(self._big * self.multiplier)))
        else:
            new_small = self._small + self.add_small_blind
            new_big = max(new_small, self._big + self.add_big_blind)
        return new_small, new_big

    # ------------------------------------------------------------------ 展示
    def countdown_text(self, now: float | None = None) -> str:
        if not self.enabled:
            return "盲注升级：关闭"
        if not self._started:
            return "第一手开始后计时"
        parts: list[str] = []
        if self.mode in ("time", "both"):
            seconds = int(self.seconds_until_next(now) or 0)
            minutes, sec = divmod(max(0, seconds), 60)
            parts.append(f"{minutes:02d}:{sec:02d}")
        if self.mode in ("hands", "both"):
            remaining = self.hands_until_next()
            parts.append(f"{remaining} 手")
        return "下一级 " + " / ".join(parts)
