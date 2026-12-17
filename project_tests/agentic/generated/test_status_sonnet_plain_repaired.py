from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from hc.api.models import Check

NOW = datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


def make_check(**kwargs):
    defaults = dict(
        kind="simple",
        status="up",
        timeout=timedelta(days=1),
        grace=timedelta(hours=1),
        last_ping=NOW - timedelta(hours=2),
        last_start=None,
        schedule="* * * * *",
        tz="UTC",
    )
    defaults.update(kwargs)
    return Check(**defaults)


@pytest.fixture(autouse=True)
def frozen_now():
    with patch("hc.api.models.now", return_value=NOW):
        yield


@pytest.mark.parametrize("status", ["new", "paused", "down"])
def test_grace_start_none_for_inactive_status(status):
    check = make_check(status=status, last_ping=None)
    assert check.get_grace_start() is None


def test_grace_start_simple_up():
    last_ping = NOW - timedelta(hours=3)
    check = make_check(last_ping=last_ping, timeout=timedelta(days=2))
    assert check.get_grace_start() == last_ping + timedelta(days=2)


def test_grace_start_cron_up():
    last_ping = datetime(2024, 6, 1, 10, 30, 0, tzinfo=timezone.utc)
    check = make_check(kind="cron", schedule="0 * * * *", last_ping=last_ping)
    assert check.get_grace_start() == datetime(2024, 6, 1, 11, 0, 0, tzinfo=timezone.utc)


def test_grace_start_cron_result_is_utc():
    last_ping = datetime(2024, 6, 1, 10, 30, 0, tzinfo=timezone.utc)
    check = make_check(
        kind="cron", schedule="0 * * * *", last_ping=last_ping, tz="Europe/Sofia"
    )
    result = check.get_grace_start()
    assert result.utcoffset() == timedelta(0)
    assert result == datetime(2024, 6, 1, 11, 0, 0, tzinfo=timezone.utc)


def test_grace_start_cron_respects_timezone():
    last_ping = datetime(2024, 6, 1, 0, 0, 0, tzinfo=timezone.utc)
    check = make_check(
        kind="cron", schedule="0 12 * * *", last_ping=last_ping, tz="Europe/Sofia"
    )
    assert check.get_grace_start() == datetime(2024, 6, 1, 9, 0, 0, tzinfo=timezone.utc)


def test_grace_start_oncalendar_up():
    last_ping = datetime(2024, 6, 1, 10, 30, 0, tzinfo=timezone.utc)
    check = make_check(kind="oncalendar", schedule="hourly", last_ping=last_ping)
    assert check.get_grace_start() == datetime(2024, 6, 1, 11, 0, 0, tzinfo=timezone.utc)


def test_grace_start_oncalendar_exhausted_returns_none():
    last_ping = datetime(2024, 6, 1, 10, 30, 0, tzinfo=timezone.utc)
    check = make_check(kind="oncalendar", schedule="2020-01-01", last_ping=last_ping)
    assert check.get_grace_start() is None


def test_grace_start_with_started_uses_earlier_last_start():
    last_ping = NOW - timedelta(hours=3)
    last_start = NOW - timedelta(days=5)
    check = make_check(last_ping=last_ping, last_start=last_start)
    assert check.get_grace_start() == last_start


def test_grace_start_with_started_keeps_earlier_expected_time():
    last_ping = NOW - timedelta(days=1, minutes=10)
    last_start = NOW - timedelta(minutes=1)
    check = make_check(last_ping=last_ping, last_start=last_start)
    assert check.get_grace_start() == last_ping + check.timeout


def test_grace_start_without_started_ignores_last_start():
    last_ping = NOW - timedelta(hours=3)
    check = make_check(last_ping=last_ping, last_start=NOW - timedelta(days=5))
    assert check.get_grace_start(with_started=False) == last_ping + check.timeout


def test_grace_start_new_check_with_last_start():
    last_start = NOW - timedelta(minutes=5)
    check = make_check(status="new", last_ping=None, last_start=last_start)
    assert check.get_grace_start() == last_start


def test_grace_start_down_ignores_last_start():
    check = make_check(
        status="down", last_ping=None, last_start=NOW - timedelta(minutes=5)
    )
    assert check.get_grace_start() is None


@pytest.mark.parametrize("status", ["new", "paused", "down"])
def test_status_passthrough_for_inactive(status):
    check = make_check(status=status, last_ping=None)
    assert check.get_status() == status


def test_status_up_before_grace_start():
    check = make_check(last_ping=NOW - timedelta(hours=1))
    assert check.get_status() == "up"


def test_status_grace_at_grace_start_boundary():
    check = make_check(last_ping=NOW - check_timeout())
    assert check.get_status() == "grace"


def check_timeout():
    return timedelta(days=1)


def test_status_grace_inside_grace_period():
    check = make_check(last_ping=NOW - timedelta(days=1, minutes=30))
    assert check.get_status() == "grace"


def test_status_down_at_grace_end_boundary():
    check = make_check(last_ping=NOW - timedelta(days=1, hours=1))
    assert check.get_status() == "down"


def test_status_down_after_grace_end():
    check = make_check(last_ping=NOW - timedelta(days=3))
    assert check.get_status() == "down"


def test_status_up_just_before_grace_start():
    check = make_check(last_ping=NOW - timedelta(days=1) + timedelta(seconds=1))
    assert check.get_status() == "up"


def test_status_cron_grace():
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=datetime(2024, 6, 1, 11, 30, 0, tzinfo=timezone.utc),
    )
    assert check.get_status() == "grace"


def test_status_cron_down():
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=datetime(2024, 6, 1, 10, 30, 0, tzinfo=timezone.utc),
        grace=timedelta(minutes=30),
    )
    assert check.get_status() == "down"


def test_status_oncalendar_exhausted_stays_up():
    check = make_check(
        kind="oncalendar",
        schedule="2020-01-01",
        last_ping=NOW - timedelta(days=100),
    )
    assert check.get_status() == "up"


def test_status_started_within_grace_with_flag():
    check = make_check(last_start=NOW - timedelta(minutes=10))
    assert check.get_status(with_started=True) == "started"


def test_status_started_within_grace_without_flag():
    check = make_check(last_start=NOW - timedelta(minutes=10))
    assert check.get_status() == "up"


def test_status_started_new_check_with_flag():
    check = make_check(
        status="new", last_ping=None, last_start=NOW - timedelta(minutes=10)
    )
    assert check.get_status(with_started=True) == "started"


def test_status_started_new_check_without_flag():
    check = make_check(
        status="new", last_ping=None, last_start=NOW - timedelta(minutes=10)
    )
    assert check.get_status() == "new"


def test_status_down_when_start_exceeds_grace():
    check = make_check(last_start=NOW - timedelta(hours=1, seconds=1))
    assert check.get_status(with_started=True) == "down"


def test_status_down_when_start_exactly_grace_old():
    check = make_check(last_start=NOW - timedelta(hours=1))
    assert check.get_status() == "down"


def test_status_start_overrides_paused_when_exceeding_grace():
    check = make_check(
        status="paused", last_ping=None, last_start=NOW - timedelta(hours=2)
    )
    assert check.get_status() == "down"
