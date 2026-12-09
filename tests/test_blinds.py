from poker.blinds import BlindManager


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_time_upgrade_and_pause_resume() -> None:
    clock = FakeClock()
    manager = BlindManager(
        5,
        10,
        enabled=True,
        mode="time",
        minutes_per_level=10,
        clock=clock,
    )
    manager.start()
    clock.now = 300
    manager.pause()
    clock.now = 900
    manager.resume()
    clock.now = 1199
    assert manager.check_time_between_hands() == []
    clock.now = 1200
    events = manager.check_time_between_hands()
    assert len(events) == 1
    assert (manager.small_blind, manager.big_blind) == (10, 20)
    assert manager.level_number == 2
    assert events[0].reason == "时间"


def test_hand_upgrade_resets_counter_and_time() -> None:
    clock = FakeClock()
    manager = BlindManager(
        5,
        10,
        enabled=True,
        mode="both",
        minutes_per_level=10,
        hands_per_level=3,
        clock=clock,
    )
    manager.start()
    clock.now = 100
    assert manager.on_hand_completed() == []
    assert manager.on_hand_completed() == []
    # 第三次完成触发手数升级，同时重置计时。
    events = manager.on_hand_completed()
    assert events and events[0].reason == "手数"
    assert (manager.small_blind, manager.big_blind) == (10, 20)
    assert manager.hands_completed_in_level == 0
    assert manager.seconds_until_next() == 600


def test_additive_increase() -> None:
    manager = BlindManager(
        5,
        10,
        enabled=True,
        mode="hands",
        hands_per_level=1,
        increase_kind="add",
        add_small_blind=10,
        add_big_blind=20,
    )
    manager.start()
    events = manager.on_hand_completed()
    assert events
    assert (manager.small_blind, manager.big_blind) == (15, 30)


def test_disabled_never_upgrades() -> None:
    clock = FakeClock()
    manager = BlindManager(
        5,
        10,
        enabled=False,
        mode="time",
        minutes_per_level=1,
        clock=clock,
    )
    manager.start()
    clock.now = 9999
    assert manager.check_time_between_hands() == []
    assert manager.on_hand_completed() == []
    assert (manager.small_blind, manager.big_blind) == (5, 10)
