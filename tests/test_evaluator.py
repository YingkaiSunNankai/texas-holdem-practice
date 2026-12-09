from poker.cards import Card
from poker.evaluator import describe_score, evaluate


def c(rank: int, suit: int) -> Card:
    return Card(rank, suit)


def test_royal_flush_beats_quads() -> None:
    royal = [c(14, 0), c(13, 0), c(12, 0), c(11, 0), c(10, 0), c(2, 1), c(3, 2)]
    quads = [c(9, 0), c(9, 1), c(9, 2), c(9, 3), c(14, 0), c(2, 1), c(3, 2)]
    assert evaluate(royal)[0] == 8
    assert evaluate(quads)[0] == 7
    assert evaluate(royal) > evaluate(quads)


def test_steel_wheel_and_straight_ordering() -> None:
    wheel = [c(14, 0), c(2, 1), c(3, 2), c(4, 3), c(5, 0), c(9, 1), c(10, 2)]
    six_high = [c(2, 0), c(3, 1), c(4, 2), c(5, 3), c(6, 0), c(9, 1), c(10, 2)]
    assert evaluate(wheel) == (4, 5)
    assert evaluate(six_high) == (4, 6)
    assert evaluate(six_high) > evaluate(wheel)


def test_full_house_uses_best_trip() -> None:
    cards = [c(14, 0), c(14, 1), c(14, 2), c(13, 0), c(13, 1), c(2, 2), c(3, 3)]
    score = evaluate(cards)
    assert score == (6, 14, 13)


def test_flush_and_two_pair_kickers() -> None:
    flush = [c(14, 0), c(11, 0), c(9, 0), c(7, 0), c(5, 0), c(2, 1), c(3, 2)]
    two_pair = [c(14, 0), c(14, 1), c(13, 0), c(13, 1), c(9, 2), c(4, 3), c(2, 2)]
    assert evaluate(flush)[0] == 5
    assert evaluate(two_pair)[0] == 2
    assert evaluate(flush) > evaluate(two_pair)


def test_seven_card_best_five_is_selected() -> None:
    cards = [
        c(14, 0), c(13, 0), c(12, 0), c(11, 0), c(10, 0),  # 同花顺
        c(9, 1), c(8, 2),
    ]
    assert evaluate(cards) == (8, 14)


def test_describe_hand() -> None:
    score = evaluate([c(14, 0), c(14, 1), c(13, 0), c(13, 1), c(9, 2), c(4, 3), c(2, 2)])
    assert "两对" in describe_score(score)
