import pytest

from fhempy.lib.tuya import poll_schedule


@pytest.fixture(autouse=True)
def no_slots(mocker):
    mocker.patch.object(poll_schedule, "_slots", set())


def test_devices_are_spread_over_the_interval():
    slots = [poll_schedule.acquire() for _ in range(10)]
    times = sorted(poll_schedule.next_time(slot, 10, 1000.0) for slot in slots)

    assert all(1000 < t <= 1010 for t in times)
    gaps = [b - a for a, b in zip(times, times[1:])]
    # evenly spread would be 1 s
    assert min(gaps) > 0.5


def test_first_request_is_within_one_interval():
    for slot in range(20):
        assert 0 < poll_schedule.next_time(slot, 10, 1234.5) - 1234.5 <= 10


def test_free_slot_is_used_again():
    slots = [poll_schedule.acquire() for _ in range(3)]
    poll_schedule.release(slots[1])
    assert poll_schedule.acquire() == slots[1]
