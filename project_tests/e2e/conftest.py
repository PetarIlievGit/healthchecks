import pytest

from pages.login_page import LoginPage

APP_URL = "http://localhost:8000"
EMAIL = "admin@test.com"
PASSWORD = "admin"


@pytest.fixture
def app_url():
    return APP_URL


@pytest.fixture(scope="session")
def auth_state(browser, tmp_path_factory):
    path = tmp_path_factory.mktemp("auth") / "state.json"
    context = browser.new_context()
    page = context.new_page()
    login = LoginPage(page, APP_URL)
    login.open()
    login.login(EMAIL, PASSWORD)
    page.get_by_role("button", name="Add Check").wait_for()
    checks_url = page.url
    context.storage_state(path=path)
    context.close()
    return {"path": path, "checks_url": checks_url}


@pytest.fixture
def logged_in_page(browser, auth_state):
    context = browser.new_context(storage_state=auth_state["path"])
    page = context.new_page()
    page.goto(auth_state["checks_url"])
    yield page
    context.close()