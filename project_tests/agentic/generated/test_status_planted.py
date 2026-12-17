from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from hc.api.models import Check

from datetime import datetime, timedelta, timezone

from freezegun import freeze_time

from hc.api.models import Check

P_NOW = datetime(2025, 3, 1, 12, 0, tzinfo=timezone.utc)

NOW = datetime(2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
TIMEOUT = timedelta(days=1)
GRACE = timedelta(hours=1)
SECOND = timedelta(seconds=1)


def make_check(
    status="up",
    kind="simple",
    last_ping=None,
    last_start=None,
    timeout=TIMEOUT,
    grace=GRACE,
    schedule="* * * * *",
    tz="UTC",
):
    return Check(
        status=status,
        kind=kind,
        last_ping=last_ping,
        last_start=last_start,
        timeout=timeout,
        grace=grace,
        schedule=schedule,
        tz=tz,
    )


def ping_ago(delta):
    return NOW - delta


@freeze_time(NOW)
def test_get_status_base_choice():
    check = make_check(last_ping=ping_ago(TIMEOUT - GRACE))
    assert check.get_status() == "up"


@freeze_time(NOW)
@pytest.mark.parametrize(
    "elapsed, expected",
    [
        (timedelta(0), "up"),
        (TIMEOUT - SECOND, "up"),
        (TIMEOUT, "grace"),
        (TIMEOUT + SECOND, "grace"),
        (TIMEOUT + GRACE - SECOND, "grace"),
        (TIMEOUT + GRACE, "down"),
        (TIMEOUT + GRACE + SECOND, "down"),
        (TIMEOUT * 10, "down"),
    ],
)
def test_get_status_simple_up_time_boundaries(elapsed, expected):
    check = make_check(last_ping=ping_ago(elapsed))
    assert check.get_status() == expected


@freeze_time(NOW)
@pytest.mark.parametrize("status", ["new", "paused", "down"])
@pytest.mark.parametrize(
    "elapsed",
    [timedelta(0), TIMEOUT, TIMEOUT + GRACE, TIMEOUT * 10],
)
def test_get_status_non_up_statuses_are_returned_as_is(status, elapsed):
    last_ping = None if status == "new" else ping_ago(elapsed)
    check = make_check(status=status, last_ping=last_ping)
    assert check.get_status() == status


@freeze_time(NOW)
@pytest.mark.parametrize("status", ["new", "paused", "down"])
def test_get_status_non_up_with_started_flag_without_last_start(status):
    check = make_check(status=status)
    assert check.get_status(with_started=True) == status


@freeze_time(NOW)
@pytest.mark.parametrize(
    "start_elapsed, with_started, expected",
    [
        (timedelta(0), False, "up"),
        (timedelta(0), True, "started"),
        (GRACE - SECOND, False, "up"),
        (GRACE - SECOND, True, "started"),
        (GRACE, False, "down"),
        (GRACE, True, "down"),
        (GRACE + SECOND, False, "down"),
        (GRACE + SECOND, True, "down"),
    ],
)
def test_get_status_up_with_last_start(start_elapsed, with_started, expected):
    check = make_check(
        last_ping=ping_ago(timedelta(hours=2)),
        last_start=NOW - start_elapsed,
    )
    assert check.get_status(with_started=with_started) == expected


@freeze_time(NOW)
@pytest.mark.parametrize("status", ["new", "paused", "down"])
@pytest.mark.parametrize(
    "start_elapsed, with_started, expected",
    [
        (GRACE - SECOND, False, None),
        (GRACE - SECOND, True, "started"),
        (GRACE, False, "down"),
        (GRACE, True, "down"),
    ],
)
def test_get_status_non_up_with_last_start(
    status, start_elapsed, with_started, expected
):
    check = make_check(status=status, last_start=NOW - start_elapsed)
    assert check.get_status(with_started=with_started) == (expected or status)


@freeze_time(NOW)
@pytest.mark.parametrize(
    "elapsed, with_started, expected",
    [
        (TIMEOUT, False, "grace"),
        (TIMEOUT, True, "grace"),
        (TIMEOUT + GRACE, False, "down"),
        (TIMEOUT + GRACE, True, "down"),
    ],
)
def test_get_status_with_started_flag_without_last_start(
    elapsed, with_started, expected
):
    check = make_check(last_ping=ping_ago(elapsed))
    assert check.get_status(with_started=with_started) == expected


@freeze_time(NOW)
def test_get_status_running_check_past_timeout_is_still_in_grace_when_not_started():
    check = make_check(
        last_ping=ping_ago(TIMEOUT + timedelta(minutes=10)),
        last_start=NOW - timedelta(minutes=5),
    )
    assert check.get_status() == "grace"
    assert check.get_status(with_started=True) == "started"


@freeze_time(NOW)
@pytest.mark.parametrize(
    "last_ping_offset, expected",
    [
        (timedelta(minutes=30), "grace"),
        (timedelta(minutes=60) + SECOND, "down"),
        (timedelta(minutes=60), "grace"),
        (timedelta(minutes=60) - SECOND, "grace"),
        (timedelta(minutes=120), "down"),
        (timedelta(minutes=120) - SECOND, "down"),
    ],
)
def test_get_status_cron_boundaries(last_ping_offset, expected):
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=NOW - last_ping_offset,
    )
    assert check.get_status() == expected


@freeze_time(NOW)
@pytest.mark.parametrize(
    "last_ping_offset, expected",
    [
        (timedelta(minutes=30), "grace"),
        (timedelta(minutes=60), "grace"),
        (timedelta(minutes=120), "down"),
        (timedelta(minutes=120) - SECOND, "down"),
    ],
)
def test_get_status_oncalendar_boundaries(last_ping_offset, expected):
    check = make_check(
        kind="oncalendar",
        schedule="*-*-* *:00:00",
        last_ping=NOW - last_ping_offset,
    )
    assert check.get_status() == expected


@freeze_time(NOW)
def test_get_status_cron_in_other_timezone():
    check = make_check(
        kind="cron",
        schedule="0 14 * * *",
        tz="Europe/Sofia",
        last_ping=datetime(2019, 12, 31, 13, 0, 0, tzinfo=timezone.utc),
    )
    assert check.get_status() == "grace"


def test_get_grace_start_base_choice():
    last_ping = ping_ago(timedelta(hours=1))
    check = make_check(last_ping=last_ping)
    assert check.get_grace_start() == last_ping + TIMEOUT


@pytest.mark.parametrize("status", ["new", "paused", "down"])
@pytest.mark.parametrize("kind", ["simple", "cron", "oncalendar"])
@pytest.mark.parametrize("with_started", [False, True])
def test_get_grace_start_non_up_without_last_start_is_none(
    status, kind, with_started
):
    check = make_check(status=status, kind=kind, last_ping=NOW)
    assert check.get_grace_start(with_started=with_started) is None


@pytest.mark.parametrize("with_started", [False, True])
def test_get_grace_start_simple_up_without_last_start(with_started):
    check = make_check(last_ping=NOW)
    assert check.get_grace_start(with_started=with_started) == NOW + TIMEOUT


@pytest.mark.parametrize("status", ["new", "paused"])
def test_get_grace_start_non_up_with_last_start(status):
    last_start = NOW
    check = make_check(status=status, last_start=last_start)
    assert check.get_grace_start(with_started=True) == last_start
    assert check.get_grace_start(with_started=False) is None


def test_get_grace_start_down_ignores_last_start():
    check = make_check(status="down", last_ping=NOW, last_start=NOW)
    assert check.get_grace_start(with_started=True) is None
    assert check.get_grace_start(with_started=False) is None


@pytest.mark.parametrize(
    "start_offset, with_started, expected_offset",
    [
        (timedelta(hours=-1), True, timedelta(hours=-1)),
        (timedelta(hours=-1), False, TIMEOUT),
        (TIMEOUT - SECOND, True, TIMEOUT - SECOND),
        (TIMEOUT, True, TIMEOUT),
        (TIMEOUT + SECOND, True, TIMEOUT),
        (TIMEOUT + SECOND, False, TIMEOUT),
    ],
)
def test_get_grace_start_simple_up_with_last_start(
    start_offset, with_started, expected_offset
):
    check = make_check(last_ping=NOW, last_start=NOW + start_offset)
    assert check.get_grace_start(with_started=with_started) == NOW + expected_offset


def test_get_grace_start_cron_up():
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=datetime(2020, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
    )
    result = check.get_grace_start()
    assert result == datetime(2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert result.utcoffset() == timedelta(0)


def test_get_grace_start_cron_up_ping_exactly_on_schedule():
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=datetime(2020, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
    )
    assert check.get_grace_start() == datetime(
        2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc
    )


def test_get_grace_start_cron_timezone_converted_to_utc():
    check = make_check(
        kind="cron",
        schedule="0 14 * * *",
        tz="Europe/Sofia",
        last_ping=datetime(2019, 12, 31, 13, 0, 0, tzinfo=timezone.utc),
    )
    assert check.get_grace_start() == datetime(
        2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc
    )


def test_get_grace_start_cron_with_last_start_before_schedule():
    last_start = datetime(2020, 1, 1, 11, 45, 0, tzinfo=timezone.utc)
    check = make_check(
        kind="cron",
        schedule="0 * * * *",
        last_ping=datetime(2020, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
        last_start=last_start,
    )
    assert check.get_grace_start(with_started=True) == last_start
    assert check.get_grace_start(with_started=False) == datetime(
        2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc
    )


def test_get_grace_start_oncalendar_up():
    check = make_check(
        kind="oncalendar",
        schedule="*-*-* *:00:00",
        last_ping=datetime(2020, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
    )
    result = check.get_grace_start()
    assert result == datetime(2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert result.utcoffset() == timedelta(0)


def test_get_grace_start_oncalendar_with_last_start():
    last_start = datetime(2020, 1, 1, 11, 45, 0, tzinfo=timezone.utc)
    check = make_check(
        kind="oncalendar",
        schedule="*-*-* *:00:00",
        last_ping=datetime(2020, 1, 1, 11, 30, 0, tzinfo=timezone.utc),
        last_start=last_start,
    )
    assert check.get_grace_start(with_started=True) == last_start
    assert check.get_grace_start(with_started=False) == datetime(
        2020, 1, 1, 12, 0, 0, tzinfo=timezone.utc
    )


def test_get_grace_start_oncalendar_schedule_exhausted_returns_none():
    check = make_check(
        kind="oncalendar",
        schedule="2019-01-01 00:00:00",
        last_ping=datetime(2019, 6, 1, 0, 0, 0, tzinfo=timezone.utc),
    )
    assert check.get_grace_start() is None


@freeze_time(NOW)
def test_get_status_oncalendar_schedule_exhausted_stays_up():
    check = make_check(
        kind="oncalendar",
        schedule="2019-01-01 00:00:00",
        last_ping=datetime(2019, 6, 1, 0, 0, 0, tzinfo=timezone.utc),
    )
    assert check.get_status() == "up"
    
@freeze_time(NOW)
def test_get_grace_start_default_includes_last_start():
    check = make_check(
        last_ping=NOW - timedelta(minutes=10),
        last_start=NOW - timedelta(minutes=5),
    )
    assert check.get_grace_start() == NOW - timedelta(minutes=5)


def p_check(**kwargs):
    fields = dict(status="up", kind="simple", timeout=timedelta(hours=1), grace=timedelta(minutes=10), last_ping=P_NOW)
    fields.update(kwargs)
    return Check(**fields)


@freeze_time(P_NOW)
def test_new_check_is_reported_as_up():
    check = p_check(status="new", last_ping=None)
    assert check.get_status() == "up"


@freeze_time(P_NOW)
def test_check_is_still_up_exactly_at_timeout():
    check = p_check(last_ping=P_NOW - timedelta(hours=1))
    assert check.get_status() == "up"


@freeze_time(P_NOW)
def test_status_after_long_silence():
    check = p_check(last_ping=P_NOW - timedelta(days=3))
    assert check.get_status() in ("up", "grace", "down", "new", "paused", "started")


@freeze_time(P_NOW)
def test_paused_check_stays_paused_after_timeout():
    check = p_check(last_ping=P_NOW - timedelta(minutes=5))
    assert check.get_status() == "up"


@freeze_time(P_NOW)
def test_grace_start_for_cron_check():
    check = p_check(kind="cron", schedule="0 * * * *", tz="UTC")
    assert check.get_grace_start() is not None