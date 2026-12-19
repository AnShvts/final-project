from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from app.errors import DomainError
from app.schemas import CreateBookingRequest
from app.security import decode_token, hash_password, issue_token, verify_password
from app.services.bookings import MSK, covered_dates, fingerprint, free_intervals, validate_interval
from app.services.calendar import CalendarService


def payload(start, duration):
    return CreateBookingRequest(resource_id=1, starts_at=start, ends_at=start + duration)


def test_minimum_and_maximum_duration_inclusive():
    now = datetime(2030, 1, 1, tzinfo=UTC)
    start = now + timedelta(days=1)
    for minutes in (15, 480):
        assert validate_interval(payload(start, timedelta(minutes=minutes)), now)


@pytest.mark.parametrize("minutes", [14, 481])
def test_outside_duration_boundaries(minutes):
    now = datetime(2030, 1, 1, tzinfo=UTC)
    with pytest.raises(DomainError) as exc:
        validate_interval(payload(now + timedelta(days=1), timedelta(minutes=minutes)), now)
    assert exc.value.details[0]["field"] == "ends_at"


def test_midnight_end_does_not_include_next_date():
    starts = datetime(2030, 1, 1, 23, 0, tzinfo=MSK)
    assert list(covered_dates(starts, starts + timedelta(hours=1))) == [date(2030, 1, 1)]
    assert list(covered_dates(starts, starts + timedelta(hours=2))) == [date(2030, 1, 1), date(2030, 1, 2)]


def test_free_slots_clip_intervals_at_day_boundaries():
    start = datetime(2030, 1, 1, tzinfo=MSK)
    end = start + timedelta(days=1)
    occupied = [
        SimpleNamespace(starts_at=start - timedelta(hours=1), ends_at=start + timedelta(hours=1)),
        SimpleNamespace(starts_at=end - timedelta(hours=1), ends_at=end + timedelta(hours=1)),
    ]
    assert free_intervals(occupied, start, end) == [
        {"starts_at": start + timedelta(hours=1), "ends_at": end - timedelta(hours=1)}
    ]


def test_fingerprint_normalizes_timezones():
    utc = datetime(2030, 1, 1, 10, tzinfo=UTC)
    first = payload(utc, timedelta(hours=1))
    second = payload(utc.astimezone(MSK), timedelta(hours=1))
    assert fingerprint(first) == fingerprint(second)


@pytest.mark.asyncio
async def test_calendar_caches_a_successful_response():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, text="0")

    async with httpx.AsyncClient(base_url="http://stub", transport=httpx.MockTransport(handler)) as client:
        calendar = CalendarService(client)
        day = date(2030, 1, 1)
        assert await calendar.is_workday(day) == (True, False)
        assert await calendar.is_workday(day) == (True, False)
        assert calls == 1


@pytest.mark.asyncio
async def test_calendar_does_not_retry_client_error():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(400)

    async with httpx.AsyncClient(base_url="http://stub", transport=httpx.MockTransport(handler)) as client:
        calendar = CalendarService(client, attempts=3)
        assert await calendar.is_workday(date(2030, 1, 5)) == (False, True)
        assert calls == 1


@pytest.mark.asyncio
async def test_calendar_retries_server_failure():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503 if calls == 1 else 200, text="0")

    async with httpx.AsyncClient(base_url="http://stub", transport=httpx.MockTransport(handler)) as client:
        calendar = CalendarService(client)
        assert await calendar.is_workday(date(2030, 1, 2)) == (True, False)
        assert calls == 2


def test_password_is_hashed_and_checked():
    digest = hash_password("sample")
    assert digest != "sample"
    assert verify_password("sample", digest)
    assert not verify_password("wrong", digest)


def test_invalid_signature_rejected():
    token = issue_token(1, "unit-test-key", 60)
    assert decode_token(token, "unit-test-key") == 1
    with pytest.raises(DomainError):
        decode_token(token, "different-test-key")
