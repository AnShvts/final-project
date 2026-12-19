import asyncio

import pytest

from tests.acceptance.conftest import assert_error_shape

pytestmark = pytest.mark.asyncio


async def test_admin_adds_equipment(admin, resource):
    response = await admin.post(f"/resources/{resource['id']}/equipment", json={"kind": "projector"})
    assert response.status_code == 201, response.text
    assert response.json()["resource_id"] == resource["id"]
    assert response.json()["kind"] == "projector"
    assert set(response.json()) == {"id", "kind", "resource_id", "created_at"}


async def test_employee_can_read_but_cannot_add(admin, alice, resource):
    url = f"/resources/{resource['id']}/equipment"
    assert (await admin.post(url, json={"kind": "whiteboard"})).status_code == 201
    listed = await alice.get(url)
    assert listed.status_code == 200
    assert [x["kind"] for x in listed.json()["data"]] == ["whiteboard"]
    denied = await alice.post(url, json={"kind": "video_conference"})
    assert denied.status_code == 403
    assert_error_shape(denied.json(), "FORBIDDEN")


async def test_duplicate_equipment_conflict(admin, resource):
    url = f"/resources/{resource['id']}/equipment"
    assert (await admin.post(url, json={"kind": "projector"})).status_code == 201
    duplicate = await admin.post(url, json={"kind": "projector"})
    assert duplicate.status_code == 409
    assert_error_shape(duplicate.json(), "EQUIPMENT_EXISTS")
    assert (await admin.get(url)).json()["pagination"]["total"] == 1


async def test_inactive_resource_rejects_equipment(admin, inactive_resource):
    response = await admin.post(f"/resources/{inactive_resource['id']}/equipment", json={"kind": "projector"})
    assert response.status_code == 409
    assert_error_shape(response.json(), "RESOURCE_INACTIVE")


async def test_equipment_filter_returns_only_matching_rooms(admin, alice, resource):
    second = await admin.post("/resources", json={"name": "Other equipment room", "capacity": 4})
    other = second.json()["id"]
    assert (
        await admin.post(f"/resources/{resource['id']}/equipment", json={"kind": "video_conference"})
    ).status_code == 201
    assert (await admin.post(f"/resources/{other}/equipment", json={"kind": "whiteboard"})).status_code == 201
    response = await alice.get("/equipment/resources", params={"kind": "video_conference", "limit": 100})
    assert response.status_code == 200, response.text
    ids = {item["id"] for item in response.json()["data"]}
    assert resource["id"] in ids and other not in ids


async def test_invalid_kind_is_rejected(admin, resource):
    response = await admin.post(f"/resources/{resource['id']}/equipment", json={"kind": "coffee_machine"})
    assert response.status_code == 422
    assert_error_shape(response.json(), "VALIDATION_ERROR")


async def test_equipment_of_unknown_resource_is_404(alice):
    response = await alice.get("/resources/99999999/equipment")
    assert response.status_code == 404
    assert_error_shape(response.json(), "NOT_FOUND")


async def test_concurrent_equipment_inserts_one_entry(admin, resource):
    url = f"/resources/{resource['id']}/equipment"
    responses = await asyncio.gather(*(admin.post(url, json={"kind": "whiteboard"}) for _ in range(3)))
    assert sorted(r.status_code for r in responses) == [201, 409, 409]
    assert (await admin.get(url)).json()["pagination"]["total"] == 1
