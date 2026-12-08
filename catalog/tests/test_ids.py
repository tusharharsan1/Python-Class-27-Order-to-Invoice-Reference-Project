import time
import uuid

from app.core.ids import new_id


def test_a_new_id_is_a_version_7_uuid():
    value = new_id()
    assert isinstance(value, uuid.UUID)
    assert value.version == 7
    assert value.variant == uuid.RFC_4122


def test_the_first_six_bytes_are_the_time_in_milliseconds():
    before = int(time.time() * 1000)
    value = new_id()
    after = int(time.time() * 1000)
    assert before <= int.from_bytes(value.bytes[:6], "big") <= after


def test_ids_made_in_different_milliseconds_are_in_order():
    first = new_id()
    time.sleep(0.002)
    assert first < new_id()


def test_a_thousand_ids_are_all_different():
    assert len({new_id() for _ in range(1000)}) == 1000
