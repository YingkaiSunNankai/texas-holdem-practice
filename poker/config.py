"""游戏配置。

这里放的是"默认值"和可调参数。界面只负责修改 GameSettings，
规则引擎与 AI 都只读取这些纯数据对象，避免界面和策略互相耦合。
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal


APP_NAME = "德州练习"
APP_VERSION = "1.0.0"

BlindMode = Literal["time", "hands", "both"]
IncreaseKind = Literal["multiply", "add"]


@dataclass
class AIConfig:
    """AI 行为参数。

    修改这里即可调整所有电脑玩家。默认值刻意保持保守：
    分数凯利 + 1500 次蒙特卡洛，既符合需求，也不会让每步思考太久。
    """

    # 蒙特卡洛模拟次数（需求建议 1000-5000）
    simulations: int = 1500
    # 分数凯利比例，1/4 凯利 = 0.25
    kelly_fraction: float = 0.25
    # 三种行为分支的概率，合计必须为 1
    optimal_probability: float = 0.85
    bluff_probability: float = 0.10
    random_probability: float = 0.05
    # "最优决策"中，胜率达到多少才主动加注/下注
    raise_equity_threshold: float = 0.60
    # 面对下注时，胜率低于底池赔率多少才弃牌（留一点容错空间）
    fold_pot_odds_margin: float = 0.015
    # 诈唬下注占底池的比例范围
    bluff_pot_fraction_min: float = 0.45
    bluff_pot_fraction_max: float = 0.75
    # AI 思考延迟（秒）
    thinking_delay_min: float = 0.8
    thinking_delay_max: float = 1.5
    # 玩家弃牌后，AI 互相行动时额外增加的节奏延迟（秒）
    post_fold_delay_bonus: float = 0.4
    # 下注额按当前大盲的整数倍取整
    bet_round_to_big_blind: bool = True
    # 随机分支是否允许直接全下（关闭可让随机动作更温和）
    random_all_in_allowed: bool = True
    # 蒙特卡洛随机种子；None 表示每局随机
    equity_seed: int | None = None

    def validate(self) -> None:
        if not 1000 <= self.simulations <= 5000:
            raise ValueError("蒙特卡洛次数必须在 1000 到 5000 之间")
        if not 0.0 < self.kelly_fraction <= 1.0:
            raise ValueError("凯利比例必须在 (0, 1] 之间")
        probs = (
            self.optimal_probability
            + self.bluff_probability
            + self.random_probability
        )
        if abs(probs - 1.0) > 1e-9:
            raise ValueError("AI 三种行为概率之和必须为 1")
        if min(
            self.optimal_probability,
            self.bluff_probability,
            self.random_probability,
        ) < 0:
            raise ValueError("AI 行为概率不能为负数")
        if not 0.0 <= self.raise_equity_threshold <= 1.0:
            raise ValueError("加注胜率阈值必须在 [0, 1] 之间")
        if self.thinking_delay_min < 0 or self.thinking_delay_max < self.thinking_delay_min:
            raise ValueError("AI 思考延迟参数不合法")
        if self.post_fold_delay_bonus < 0:
            raise ValueError("玩家弃牌后的 AI 延迟不能为负数")
        if self.bluff_pot_fraction_min > self.bluff_pot_fraction_max:
            raise ValueError("诈唬底池比例范围不合法")


@dataclass
class GameSettings:
    """一局游戏的全部可配置参数。"""

    starting_stack: int = 1000
    ai_players: int = 3
    small_blind: int = 5
    big_blind: int = 10

    # 盲注升级（默认关闭）
    enable_blind_increase: bool = False
    blind_mode: BlindMode = "time"  # time / hands / both
    minutes_per_level: int = 10
    hands_per_level: int = 20
    increase_kind: IncreaseKind = "multiply"
    blind_multiplier: float = 2.0
    add_small_blind: int = 10
    add_big_blind: int = 20

    ai: AIConfig = field(default_factory=AIConfig)

    def __post_init__(self) -> None:
        # 初始大盲固定为小盲的两倍。big_blind 仍保留为字段，
        # 供规则引擎和 AI 直接读取，避免在下游重复计算。
        self.big_blind = self.small_blind * 2

    @property
    def total_players(self) -> int:
        return self.ai_players + 1

    def validate(self) -> None:
        if not 1 <= self.ai_players <= 7:
            raise ValueError("电脑玩家数量必须在 1 到 7 之间")
        if self.starting_stack < 1:
            raise ValueError("初始筹码必须大于 0")
        if self.small_blind < 1 or self.big_blind < 1:
            raise ValueError("盲注必须大于 0")
        if self.small_blind > self.big_blind:
            raise ValueError("小盲不能大于大盲")
        if self.starting_stack < self.big_blind:
            raise ValueError("初始筹码不能少于一个大盲")
        if self.blind_mode not in ("time", "hands", "both"):
            raise ValueError("未知的升盲触发方式")
        if self.increase_kind not in ("multiply", "add"):
            raise ValueError("未知的升盲方式")
        if self.minutes_per_level < 1:
            raise ValueError("时间间隔至少 1 分钟")
        if self.hands_per_level < 1:
            raise ValueError("手数间隔至少 1 手")
        if self.blind_multiplier <= 1.0:
            raise ValueError("升盲倍率必须大于 1")
        if self.add_small_blind < 1 or self.add_big_blind < 1:
            raise ValueError("固定增量必须大于 0")
        self.ai.validate()

    def copy_with(self, **changes: object) -> "GameSettings":
        return replace(self, **changes)


# 默认 AI 参数；README 中会说明在哪调整。
DEFAULT_AI_CONFIG = AIConfig()
