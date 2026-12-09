"""AI 对手决策。

每个 AI 行动前都会：
1. 用蒙特卡洛估算当前手牌权益；
2. 用底池赔率近似赔率，计算分数凯利下注额；
3. 按 85% 最优 / 10% 诈唬 / 5% 随机 的配置选择行为。

注意：AI 只读取 AIContext，不直接访问牌桌或界面。因此它可以安全地在
后台线程中计算，返回结果后再由界面应用到规则引擎。
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable

from .cards import Card
from .config import AIConfig
from .equity import EquityResult, simulate_equity


@dataclass(frozen=True)
class AIContext:
    hole_cards: tuple[Card, ...]
    board: tuple[Card, ...]
    opponent_count: int
    pot: int
    to_call: int
    stack: int
    street_bet: int
    current_bet: int
    big_blind: int
    min_raise_to: int
    max_raise_to: int
    can_fold: bool
    can_check: bool
    can_call: bool
    can_raise: bool
    can_all_in: bool


@dataclass(frozen=True)
class AIDecision:
    action: str  # fold / check / call / raise / all_in
    amount: int
    equity: float
    branch: str
    note: str = ""


def _normalized_roll(config: AIConfig, rng: random.Random) -> tuple[float, str]:
    total = (
        config.optimal_probability
        + config.bluff_probability
        + config.random_probability
    )
    if total <= 0:
        return 0.0, "最优"
    roll = rng.random() * total
    if roll < config.optimal_probability:
        return roll, "最优"
    if roll < config.optimal_probability + config.bluff_probability:
        return roll, "诈唬"
    return roll, "随机"


def _round_to_blind(amount: int, big_blind: int, enabled: bool) -> int:
    if not enabled or big_blind <= 0:
        return amount
    units = max(1, int(round(amount / big_blind)))
    return units * big_blind


def _legal_raise_target(
    context: AIContext,
    raw_target: int,
    config: AIConfig,
    *,
    allow_all_in: bool = True,
) -> int | None:
    if not context.can_raise or context.max_raise_to <= context.current_bet:
        return None
    if context.max_raise_to < context.min_raise_to:
        # 只有短码全下才能加注；普通加注不可用。
        return context.max_raise_to if allow_all_in and context.can_all_in else None

    target = _round_to_blind(raw_target, context.big_blind, config.bet_round_to_big_blind)
    target = max(context.min_raise_to, target)
    target = min(context.max_raise_to, target)
    if target <= context.current_bet:
        return None
    if target < context.min_raise_to:
        return None
    return target


def kelly_target(context: AIContext, config: AIConfig, equity: float) -> int | None:
    """基于底池赔率与分数凯利，给出一个合法的"加注到"金额。"""
    if not context.can_raise:
        return None

    # 净赔率 b ≈ 底池 / 跟注额；没有跟注时用一个大盲作为风险单位。
    risk_unit = context.to_call if context.to_call > 0 else max(1, context.big_blind)
    pot_odds_b = max(0.01, context.pot / risk_unit)
    p = max(0.0, min(1.0, equity))
    full_kelly = p - (1.0 - p) / pot_odds_b
    if full_kelly <= 0:
        return None

    fraction = min(1.0, max(0.0, full_kelly * config.kelly_fraction))
    budget = int(context.stack * fraction)
    if budget <= 0:
        return None

    raw_target = context.street_bet + budget
    return _legal_raise_target(context, raw_target, config)


def _fallback(context: AIContext) -> AIDecision:
    if context.can_check:
        return AIDecision("check", 0, 0.0, "", "无合法加注，过牌")
    if context.can_call:
        return AIDecision("call", context.to_call, 0.0, "", "无合法加注，跟注")
    if context.can_fold:
        return AIDecision("fold", 0, 0.0, "", "无合法动作，弃牌")
    return AIDecision("check", 0, 0.0, "", "兜底过牌")


def _optimal_decision(
    context: AIContext,
    config: AIConfig,
    equity: float,
    rng: random.Random,
) -> AIDecision:
    pot_odds = (
        context.to_call / (context.pot + context.to_call)
        if context.to_call > 0 and (context.pot + context.to_call) > 0
        else 0.0
    )

    if context.to_call > 0:
        # 胜率明显低于底池赔率时弃牌；留出小容错避免边缘过度弃牌。
        if (
            context.can_fold
            and equity + config.fold_pot_odds_margin < pot_odds
        ):
            return AIDecision(
                "fold",
                0,
                equity,
                "最优",
                f"胜率 {equity:.1%} 低于底池赔率 {pot_odds:.1%}",
            )

        if equity >= config.raise_equity_threshold:
            target = kelly_target(context, config, equity)
            if target is not None:
                return AIDecision(
                    "raise",
                    target,
                    equity,
                    "最优",
                    "强牌 + 分数凯利加注",
                )
        if context.can_call:
            return AIDecision(
                "call",
                context.to_call,
                equity,
                "最优",
                "胜率覆盖底池赔率，跟注",
            )
    else:
        if equity >= config.raise_equity_threshold:
            target = kelly_target(context, config, equity)
            if target is not None:
                return AIDecision(
                    "raise",
                    target,
                    equity,
                    "最优",
                    "强牌 + 分数凯利下注",
                )
        if context.can_check:
            return AIDecision("check", 0, equity, "最优", "胜率不足，过牌")

    return _fallback(context)


def _bluff_decision(
    context: AIContext,
    config: AIConfig,
    equity: float,
    rng: random.Random,
) -> AIDecision:
    if context.can_raise:
        fraction = rng.uniform(
            config.bluff_pot_fraction_min,
            config.bluff_pot_fraction_max,
        )
        pot_after_call = context.pot + context.to_call
        raise_by = max(context.big_blind, int(pot_after_call * fraction))
        raw_target = context.current_bet + raise_by
        target = _legal_raise_target(context, raw_target, config)
        if target is not None:
            return AIDecision(
                "raise",
                target,
                equity,
                "诈唬",
                "中等幅度诈唬加注",
            )
    return _fallback(context)


def _random_decision(
    context: AIContext,
    config: AIConfig,
    equity: float,
    rng: random.Random,
) -> AIDecision:
    actions: list[str] = []
    if context.can_fold:
        actions.append("fold")
    if context.can_check:
        actions.append("check")
    if context.can_call:
        actions.append("call")
    if context.can_raise:
        actions.append("raise")
    if context.can_all_in and config.random_all_in_allowed:
        actions.append("all_in")
    if not actions:
        return _fallback(context)

    action = rng.choice(actions)
    if action == "raise":
        lo = max(context.min_raise_to, context.current_bet + 1)
        hi = context.max_raise_to
        if lo <= hi:
            step = max(1, context.big_blind) if config.bet_round_to_big_blind else 1
            # 在合法区间里取一个按大盲对齐的随机值；失败则回退最小值。
            candidates = list(range(lo, hi + 1, step))
            if not candidates or candidates[-1] != hi:
                candidates.append(hi)
            target = rng.choice(candidates)
            return AIDecision("raise", target, equity, "随机", "随机加注额")
        return _fallback(context)
    if action == "all_in":
        return AIDecision("all_in", context.max_raise_to, equity, "随机", "随机全下")
    if action == "call":
        return AIDecision("call", context.to_call, equity, "随机", "随机跟注")
    if action == "check":
        return AIDecision("check", 0, equity, "随机", "随机过牌")
    return AIDecision("fold", 0, equity, "随机", "随机弃牌")


def decide(
    context: AIContext,
    config: AIConfig | None = None,
    rng: random.Random | None = None,
    equity_estimator: Callable[..., EquityResult] = simulate_equity,
) -> AIDecision:
    """计算一次 AI 决策。该函数是纯函数式入口，可安全在线程中运行。"""
    config = config or AIConfig()
    rng = rng or random.Random()

    equity_result = equity_estimator(
        context.hole_cards,
        context.board,
        context.opponent_count,
        config.simulations,
        rng=rng,
    )
    equity = equity_result.equity

    _, branch = _normalized_roll(config, rng)
    if branch == "最优":
        decision = _optimal_decision(context, config, equity, rng)
    elif branch == "诈唬":
        decision = _bluff_decision(context, config, equity, rng)
    else:
        decision = _random_decision(context, config, equity, rng)
    return AIDecision(
        action=decision.action,
        amount=decision.amount,
        equity=equity,
        branch=decision.branch or branch,
        note=decision.note,
    )
