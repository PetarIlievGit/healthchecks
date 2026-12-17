import pytest

from pages.login_page import LoginPage

EMAIL = "admin@test.com"
PASSWORD = "admin"


@pytest.fixture
def app_url():
    return "http://localhost:8000"


@pytest.fixture
def logged_in_page(page, app_url):
    login = LoginPage(page, app_url)
    login.open()
    login.login(EMAIL, PASSWORD)
    return page