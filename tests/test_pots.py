from poker.pots import build_side_pots


def test_three_way_side_pots() -> None:
    pots = build_side_pots([100, 50, 20], [False, False, False])
    assert [(p.amount, p.eligible) for p in pots] == [
        (60, (0, 1, 2)),
        (60, (0, 1)),
        (50, (0,)),
    ]
    assert sum(p.amount for p in pots) == 170


def test_folded_contribution_stays_as_dead_money() -> None:
    pots = build_side_pots([100, 100, 40], [True, False, False])
    assert [(p.amount, p.eligible) for p in pots] == [
        (120, (1, 2)),
        (120, (1,)),
    ]


def test_uncalled_bet_becomes_single_eligible_pot() -> None:
    pots = build_side_pots([60, 20], [False, False])
    assert [(p.amount, p.eligible) for p in pots] == [
        (40, (0, 1)),
        (40, (0,)),
    ]


def test_all_equal_contributions_one_pot() -> None:
    pots = build_side_pots([10, 10, 10], [False, True, False])
    assert [(p.amount, p.eligible) for p in pots] == [(30, (0, 2))]
