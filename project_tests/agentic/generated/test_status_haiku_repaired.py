from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from hc.api.models import Check

UTC = timezone.utc


def at(hour: int, minute: int = 0, second: int = 0, day: int = 17) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=UTC)


LAST_PING = at(12)
T_BASE = at(12, 30)
T_BEFORE_TIMEOUT = at(12, 59, 59)
T_AT_TIMEOUT = at(13)
T_IN_GRACE = at(13, 15)
T_BEFORE_TIMEOUT_PLUS_GRACE = at(13, 29, 59)
T_AT_TIMEOUT_PLUS_GRACE = at(13, 30)
T_AFTER = at(14)

KINDS = ["simple", "cron", "oncalendar"]

SCHEDULES = {
    "simple": "* * * * *",
    "cron": "0 * * * *",
    "oncalendar": "*-*-* *:00:00",
}

TIME_CASES = [
    pytest.param(T_BEFORE_TIMEOUT, "up", id="before-timeout"),
    pytest.param(T_AT_TIMEOUT, "grace", id="at-timeout"),
    pytest.param(T_IN_GRACE, "grace", id="in-grace"),
    pytest.param(T_BEFORE_TIMEOUT_PLUS_GRACE, "grace", id="before-timeout-plus-grace"),
    pytest.param(T_AT_TIMEOUT_PLUS_GRACE, "down", id="at-timeout-plus-grace"),
    pytest.param(T_AFTER, "down", id="after-timeout-plus-grace"),
]

BOUNDARY_CASES = [
    pytest.param(T_BEFORE_TIMEOUT, "up", id="before-timeout"),
    pytest.param(T_AT_TIMEOUT, "grace", id="at-timeout"),
    pytest.param(T_BEFORE_TIMEOUT_PLUS_GRACE, "grace", id="before-timeout-plus-grace"),
    pytest.param(T_AT_TIMEOUT_PLUS_GRACE, "down", id="at-timeout-plus-grace"),
]


@pytest.fixture(autouse=True)
def frozen_clock():
    with freeze_time(T_BASE):
        yield


def make_check(**overrides) -> Check:
    kind = overrides.pop("kind", "simple")
    fields = {
        "kind": kind,
        "status": "up",
        "timeout": timedelta(hours=1),
        "grace": timedelta(minutes=30),
        "schedule": SCHEDULES[kind],
        "tz": "UTC",
        "last_ping": LAST_PING,
        "last_start": None,
    }
    fields.update(overrides)
    return Check(**fields)


def status_at(check: Check, now: datetime, with_started: bool = False) -> str:
    with freeze_time(now):
        return check.get_status(with_started=with_started)


@pytest.mark.parametrize(
    "status, expected",
    [
        pytest.param("up", "up", id="up"),
        pytest.param("new", "new", id="new"),
        pytest.param("paused", "paused", id="paused"),
        pytest.param("down", "down", id="down"),
    ],
)
def test_get_status_status_characteristic(status, expected):
    assert status_at(make_check(status=status), T_BASE) == expected


@pytest.mark.parametrize("kind", ["cron", "oncalendar"])
@pytest.mark.parametrize(
    "now, expected",
    [
        pytest.param(T_BEFORE_TIMEOUT, "up", id="before-grace-start"),
        pytest.param(T_AT_TIMEOUT, "grace", id="at-grace-start"),
    ],
)
def test_get_status_kind_characteristic(kind, now, expected):
    assert status_at(make_check(kind=kind), now) == expected


@pytest.mark.parametrize("now, expected", TIME_CASES)
def test_get_status_time_characteristic(now, expected):
    assert status_at(make_check(), now) == expected


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("now, expected", BOUNDARY_CASES)
def test_get_status_boundaries_for_every_kind(kind, now, expected):
    assert status_at(make_check(kind=kind), now) == expected


@pytest.mark.parametrize("status", ["new", "paused", "down"])
@pytest.mark.parametrize("now", [T_BASE, T_AFTER])
def test_get_status_non_up_status_ignores_time(status, now):
    assert status_at(make_check(status=status), now) == status


@pytest.mark.parametrize(
    "last_start, now, with_started, expected",
    [
        pytest.param(None, T_BASE, False, "up", id="no-last-start"),
        pytest.param(None, T_BASE, True, "up", id="no-last-start-with-started"),
        pytest.param(at(12, 20), T_BASE, False, "up", id="running-not-started-flag"),
        pytest.param(at(12, 20), T_BASE, True, "started", id="running-with-started"),
        pytest.param(at(11), T_BASE, False, "down", id="elapsed-not-started-flag"),
        pytest.param(at(11), T_BASE, True, "down", id="elapsed-with-started"),
        pytest.param(at(12), at(12, 29, 59), True, "started", id="before-start-plus-grace"),
        pytest.param(at(12), at(12, 29, 59), False, "up", id="before-start-plus-grace-no-flag"),
        pytest.param(at(12), at(12, 30), True, "down", id="at-start-plus-grace"),
        pytest.param(at(12), at(12, 30), False, "down", id="at-start-plus-grace-no-flag"),
    ],
)
def test_get_status_last_start_and_with_started(last_start, now, with_started, expected):
    check = make_check(last_start=last_start)
    assert status_at(check, now, with_started=with_started) == expected


@pytest.mark.parametrize("status", ["up", "new", "paused", "down"])
def test_get_status_running_check_reports_started(status):
    check = make_check(status=status, last_start=at(12, 20))
    assert status_at(check, T_BASE, with_started=True) == "started"


@pytest.mark.parametrize("status", ["up", "new", "paused", "down"])
def test_get_status_elapsed_start_reports_down(status):
    check = make_check(status=status, last_start=at(11))
    assert status_at(check, T_BASE, with_started=True) == "down"


def test_get_status_oncalendar_without_future_run_stays_up():
    check = make_check(kind="oncalendar", schedule="2020-01-01 00:00:00")
    assert status_at(check, T_AFTER) == "up"


@pytest.mark.parametrize(
    "timeout",
    [
        pytest.param(timedelta(minutes=1), id="one-minute"),
        pytest.param(timedelta(hours=1), id="one-hour"),
        pytest.param(timedelta(days=1), id="one-day"),
    ],
)
def test_get_grace_start_simple_is_last_ping_plus_timeout(timeout):
    check = make_check(timeout=timeout)
    assert check.get_grace_start() == LAST_PING + timeout


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("status", ["new", "paused", "down"])
def test_get_grace_start_is_none_when_not_up(kind, status):
    assert make_check(kind=kind, status=status).get_grace_start() is None


@pytest.mark.parametrize(
    "kind, schedule, tz, last_ping, expected",
    [
        pytest.param("cron", "0 * * * *", "UTC", at(12), at(13), id="cron-hourly"),
        pytest.param("cron", "0 * * * *", "UTC", at(12, 59, 59), at(13), id="cron-before-boundary"),
        pytest.param("cron", "0 * * * *", "UTC", at(13), at(14), id="cron-at-boundary"),
        pytest.param(
            "cron", "0 9 * * *", "Europe/Berlin", at(9, 30), at(8, day=18), id="cron-timezone"
        ),
        pytest.param("oncalendar", "*-*-* *:00:00", "UTC", at(12), at(13), id="oncalendar-hourly"),
        pytest.param(
            "oncalendar", "*-*-* *:00:00", "UTC", at(12, 59, 59), at(13), id="oncalendar-before-boundary"
        ),
        pytest.param("oncalendar", "*-*-* *:00:00", "UTC", at(13), at(14), id="oncalendar-at-boundary"),
    ],
)
def test_get_grace_start_schedule_based(kind, schedule, tz, last_ping, expected):
    check = make_check(kind=kind, schedule=schedule, tz=tz, last_ping=last_ping)
    assert check.get_grace_start() == expected


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    "last_start, with_started, expected",
    [
        pytest.param(None, True, at(13), id="no-last-start"),
        pytest.param(at(12, 20), False, at(13), id="last-start-ignored"),
        pytest.param(at(12, 20), True, at(12, 20), id="last-start-before-grace"),
        pytest.param(at(13), True, at(13), id="last-start-at-grace"),
        pytest.param(at(13, 30), True, at(13), id="last-start-after-grace"),
    ],
)
def test_get_grace_start_with_started(kind, last_start, with_started, expected):
    check = make_check(kind=kind, last_start=last_start)
    assert check.get_grace_start(with_started=with_started) == expected


def test_get_grace_start_defaults_to_considering_last_start():
    check = make_check(last_start=at(12, 20))
    assert check.get_grace_start() == at(12, 20)


@pytest.mark.parametrize("kind", KINDS)
def test_get_grace_start_is_none_when_down_even_if_started(kind):
    check = make_check(kind=kind, status="down", last_start=at(12, 20))
    assert check.get_grace_start(with_started=True) is None


def test_get_grace_start_oncalendar_without_future_run_is_none():
    check = make_check(kind="oncalendar", schedule="2020-01-01 00:00:00")
    assert check.get_grace_start() is None
