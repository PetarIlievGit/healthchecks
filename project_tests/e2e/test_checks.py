import uuid

from playwright.sync_api import expect

from pages.checks_page import ChecksPage


def test_new_check_turns_up_after_ping(logged_in_page, app_url):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"

    checks.add_check(name, period=1, unit="days")
    row = checks.row(name)
    expect(row).to_contain_text("Never")
    expect(row.locator(".ic-new")).to_be_visible()

    response = logged_in_page.request.get(checks.ping_url(name, app_url))
    assert response.ok

    logged_in_page.reload()
    expect(row).not_to_contain_text("Never")
    expect(row.locator(".ic-up")).to_be_visible()


def test_check_turns_down_after_fail_ping(logged_in_page, app_url):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"

    checks.add_check(name, period=1, unit="days")
    row = checks.row(name)
    expect(row.locator(".ic-new")).to_be_visible()

    response = logged_in_page.request.get(checks.ping_url(name, app_url) + "/fail")
    assert response.ok

    logged_in_page.reload()
    expect(row.locator(".ic-down")).to_be_visible()