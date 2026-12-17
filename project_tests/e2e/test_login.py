import re

from playwright.sync_api import expect

from pages.checks_page import ChecksPage
from pages.login_page import LoginPage


def test_login_with_valid_credentials(page, app_url):
    login = LoginPage(page, app_url)
    login.open()
    login.login("admin@test.com", "admin")
    expect(ChecksPage(page).add_check_button).to_be_visible()


def test_login_with_wrong_password_stays_on_login_page(page, app_url):
    login = LoginPage(page, app_url)
    login.open()
    login.login("admin@test.com", "wrongpassword")
    expect(page).to_have_url(re.compile(r"/accounts/login/"))
    expect(ChecksPage(page).add_check_button).not_to_be_visible()