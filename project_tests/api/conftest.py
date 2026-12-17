import os
import uuid

import pytest
import requests

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v3"


@pytest.fixture
def headers():
    return {"X-Api-Key": os.environ["HC_API_KEY"]}


@pytest.fixture
def new_check(headers):
    payload = {"name": f"API {uuid.uuid4().hex[:6]}", "timeout": 3600, "grace": 60}
    response = requests.post(f"{API_URL}/checks/", json=payload, headers=headers)
    check = response.json()
    check_uuid = check["ping_url"].rstrip("/").rsplit("/", 1)[-1]
    yield {"uuid": check_uuid, "name": payload["name"], "ping_url": check["ping_url"], "data": check}
    requests.delete(f"{API_URL}/checks/{check_uuid}", headers=headers)