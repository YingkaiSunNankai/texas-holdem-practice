from __future__ import annotations

import random

from poker.cards import Card
from poker.engine import Hand, Player, Street


def make_players(stacks: list[int]) -> list[Player]:
    return [
        Player(seat=i, name=f"P{i}", is_human=i == 0, stack=stack)
        for i, stack in enumerate(stacks)
    ]


def card(rank: int, suit: int) -> Card:
    return Card(rank, suit)


def test_heads_up_blinds_and_fold() -> None:
    players = make_players([1000, 1000])
    hand = Hand(players, button_seat=0, small_blind=5, big_blind=10, rng=random.Random(1))
    assert hand.sb_seat == 0
    assert hand.bb_seat == 1
    assert hand.current_seat == 0
    assert players[0].stack == 995
    assert players[1].stack == 990
    assert hand.pot_size == 15

    hand.act_fold(0)
    assert hand.complete
    assert not hand.result.showdown
    assert players[0].stack == 995
    assert players[1].stack == 1005
    assert hand.result.payouts == {1: 15}


def test_big_blind_gets_option_and_streets_advance() -> None:
    players = make_players([1000, 1000])
    hand = Hand(players, button_seat=0, small_blind=5, big_blind=10, rng=random.Random(2))
    hand.act_check_call(0)  # SB completes
    assert hand.current_seat == 1
    assert len(hand.community) == 0
    hand.act_check_call(1)  # BB checks
    assert hand.street == Street.FLOP
    assert len(hand.community) == 3
    assert hand.current_seat == 1  # 庄家左手第一位

    for _ in range(2):
        hand.act_check_call(hand.current_seat)
    assert hand.street == Street.TURN
    assert len(hand.community) == 4
    for _ in range(2):
        hand.act_check_call(hand.current_seat)
    assert hand.street == Street.RIVER
    assert len(hand.community) == 5
    for _ in range(2):
        hand.act_check_call(hand.current_seat)

    assert hand.complete
    assert hand.result is not None and hand.result.showdown
    assert sum(p.stack for p in players) == 2000
    assert hand.result.total_pot == 20


def test_three_way_side_pots_with_known_cards() -> None:
    players = make_players([100, 50, 20])
    # 发牌顺序：第一轮 P0/P1/P2，第二轮 P0/P1/P2，然后翻牌、转牌、河牌。
    deck = [
        card(14, 0), card(13, 0), card(2, 0),
        card(14, 1), card(13, 1), card(3, 1),
        card(13, 2), card(7, 3), card(2, 1),
        card(8, 0), card(9, 2),
    ]
    hand = Hand(
        players,
        button_seat=0,
        small_blind=5,
        big_blind=10,
        deck=deck,
        shuffle=False,
        rng=random.Random(3),
    )
    assert hand.current_seat == 0

    hand.act_all_in(0)
    hand.act_all_in(1)
    hand.act_all_in(2)

    assert hand.complete
    assert hand.result is not None
    assert hand.result.showdown
    assert hand.result.total_pot == 170
    # 主池 60 和边池 60 归 P1（三条 K），只有 P0 有资格的 50 归 P0。
    assert hand.result.payouts == {0: 50, 1: 120}
    assert players[0].stack == 50
    assert players[1].stack == 120
    assert players[2].stack == 0
    assert sum(p.stack for p in players) == 170


def test_short_all_in_does_not_reopen_raising() -> None:
    players = make_players([200, 200, 105])
    hand = Hand(players, button_seat=0, small_blind=5, big_blind=10, rng=random.Random(4))

    hand.act_raise_to(0, 100)
    hand.act_check_call(1)
    hand.act_all_in(2)  # 总投入 105，只比 100 多 5，不足最小加注

    assert hand.current_seat == 0
    legal = hand.legal_actions()
    assert legal.can_call
    assert legal.call_amount == 5
    assert not legal.can_raise
    assert not legal.can_all_in

    hand.act_check_call(0)
    assert hand.current_seat == 1
    legal = hand.legal_actions()
    assert not legal.can_raise
    hand.act_check_call(1)

    # P2 已全下，P0/P1 仍可在翻牌后继续下注边池；这里直接一路过牌到摊牌。
    for _ in range(3):
        while not hand.complete and hand.current_seat is not None:
            hand.act_check_call(hand.current_seat)

    assert hand.complete
    assert hand.result is not None
    assert sum(p.stack for p in players) == 505


def test_min_raise_rule() -> None:
    players = make_players([1000, 1000])
    hand = Hand(players, button_seat=0, small_blind=5, big_blind=10, rng=random.Random(5))
    # 当前下注 10，最小加注到 20
    try:
        hand.act_raise_to(0, 15)
    except ValueError as exc:
        assert "最小加注" in str(exc)
    else:
        raise AssertionError("低于最小加注应被拒绝")
    hand.act_raise_to(0, 20)
    assert hand.current_bet == 20
