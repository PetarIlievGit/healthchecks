import uuid

import pytest
import requests

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v3"

def get_status(check_uuid, headers):
    return requests.get(f"{API_URL}/checks/{check_uuid}", headers=headers).json()["status"]


def test_created_check_is_new(new_check):
    assert new_check["data"]["status"] == "new"
    assert new_check["data"]["name"] == new_check["name"]


def test_list_contains_created_check(new_check, headers):
    response = requests.get(f"{API_URL}/checks/", headers=headers)
    assert response.status_code == 200
    names = [c["name"] for c in response.json()["checks"]]
    assert new_check["name"] in names


def test_ping_turns_check_up(new_check, headers):
    response = requests.get(new_check["ping_url"])
    assert response.status_code == 200
    assert get_status(new_check["uuid"], headers) == "up"


def test_fail_ping_turns_check_down(new_check, headers):
    requests.get(new_check["ping_url"] + "/fail")
    assert get_status(new_check["uuid"], headers) == "down"


def test_pause_sets_status_paused(new_check, headers):
    requests.get(new_check["ping_url"])
    response = requests.post(f"{API_URL}/checks/{new_check['uuid']}/pause", headers=headers)
    assert response.status_code == 200
    assert get_status(new_check["uuid"], headers) == "paused"


def test_deleted_check_returns_404(new_check, headers):
    response = requests.delete(f"{API_URL}/checks/{new_check['uuid']}", headers=headers)
    assert response.status_code == 200
    assert requests.get(f"{API_URL}/checks/{new_check['uuid']}", headers=headers).status_code == 404


def test_ping_unknown_uuid_returns_404():
    response = requests.get(f"{BASE_URL}/ping/{uuid.uuid4()}")
    assert response.status_code == 404


def test_wrong_api_key_returns_401():
    response = requests.get(f"{API_URL}/checks/", headers={"X-Api-Key": "wrong-key"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    "field, value, expected_code",
    [
        ("timeout", 59, 400),
        ("timeout", 60, 201),
        ("timeout", 31536000, 201),
        ("timeout", 31536001, 400),
        ("grace", 59, 400),
        ("grace", 60, 201),
        ("grace", 31536000, 201),
        ("grace", 31536001, 400),
    ],
)
def test_create_check_boundary_values(field, value, expected_code, headers):
    payload = {"name": f"Boundary {uuid.uuid4().hex[:6]}", field: value}
    response = requests.post(f"{API_URL}/checks/", json=payload, headers=headers)
    assert response.status_code == expected_code
    if response.status_code == 201:
        check_uuid = response.json()["ping_url"].rstrip("/").rsplit("/", 1)[-1]
        requests.delete(f"{API_URL}/checks/{check_uuid}", headers=headers)