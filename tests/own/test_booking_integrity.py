import asyncio

import pytest

from tests.acceptance.conftest import assert_error_shape, idem, slot

pytestmark = pytest.mark.asyncio


async def test_two_different_employees_race_for_one_slot(alice, bob, booking_payload):
    responses = await asyncio.gather(
        alice.post("/bookings", json=booking_payload, headers=idem()),
        bob.post("/bookings", json=booking_payload, headers=idem()),
    )
    try:
        assert sorted(r.status_code for r in responses) == [201, 409]
        assert_error_shape(next(r for r in responses if r.status_code == 409).json(), "SLOT_TAKEN")
    finally:
        if responses[1].status_code == 201:
            await bob.post(f"/bookings/{responses[1].json()['id']}/cancel")


async def test_replay_after_cancel_is_original_snapshot(alice, booking_payload):
    key = idem()
    first = await alice.post("/bookings", json=booking_payload, headers=key)
    assert first.status_code == 201
    booking_id = first.json()["id"]
    # Отмена убирает бронь из списка уборки фикстуры, повтор добавляет её снова.
    # Поэтому повторяем через нейтральный отдельный клиент с тем же токеном.
    assert (await alice.post(f"/bookings/{booking_id}/cancel")).status_code == 200
    import httpx

    async with httpx.AsyncClient(base_url=alice.base_url, headers=alice.headers) as client:
        repeated = await client.post("/bookings", json=booking_payload, headers=key)
    assert repeated.status_code == 201
    assert repeated.json() == first.json()
    actual = await alice.get(f"/bookings/{booking_id}")
    assert actual.json()["status"] == "cancelled"


async def test_foreign_booking_not_in_list_or_detail(alice, bob, booking_payload):
    created = await alice.post("/bookings", json=booking_payload, headers=idem())
    assert created.status_code == 201
    bid = created.json()["id"]
    denied = await bob.get(f"/bookings/{bid}")
    assert denied.status_code == 403
    listing = await bob.get("/bookings", params={"resource_id": booking_payload["resource_id"]})
    assert listing.json()["data"] == []


async def test_same_user_parallel_limit(alice, resource):
    responses = await asyncio.gather(
        *(
            alice.post("/bookings", json=slot(resource["id"], hour=hour), headers=idem())
            for hour in (8, 9, 10, 11, 12, 13)
        )
    )
    assert [r.status_code for r in responses].count(201) == 5
    assert_error_shape(next(r for r in responses if r.status_code == 409).json(), "BOOKING_LIMIT_REACHED")
