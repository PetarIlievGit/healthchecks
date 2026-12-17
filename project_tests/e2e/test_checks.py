import uuid

from playwright.sync_api import expect
from pages.details_page import DetailsPage
from pages.checks_page import ChecksPage


def test_new_check_turns_up_after_ping(logged_in_page, app_url):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"

    checks.add_check(name, period=1, unit="days")
    row = checks.row(name)
    expect(row).to_contain_text("Never")
    expect(row.locator(".status.ic-new")).to_be_visible()

    response = logged_in_page.request.get(checks.ping_url(name, app_url))
    assert response.ok

    logged_in_page.reload()
    expect(row).not_to_contain_text("Never")
    expect(row.locator(".status.ic-up")).to_be_visible()


def test_check_turns_down_after_fail_ping(logged_in_page, app_url):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"

    checks.add_check(name, period=1, unit="days")
    row = checks.row(name)
    expect(row.locator(".status.ic-new")).to_be_visible()

    response = logged_in_page.request.get(checks.ping_url(name, app_url) + "/fail")
    assert response.ok

    logged_in_page.reload()
    expect(row.locator(".status.ic-down")).to_be_visible()
    
def test_paused_check_shows_paused_status(logged_in_page, app_url):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"
    checks.add_check(name, period=1, unit="days")
    logged_in_page.request.get(checks.ping_url(name, app_url))

    checks.open_details(name)
    details = DetailsPage(logged_in_page)
    details.pause()
    details.back_to_checks()

    expect(checks.row(name).locator(".status.ic-paused")).to_be_visible()


def test_removed_check_disappears_from_list(logged_in_page):
    checks = ChecksPage(logged_in_page)
    name = f"E2E {uuid.uuid4().hex[:6]}"
    checks.add_check(name, period=1, unit="days")
    expect(checks.row(name)).to_have_count(1)

    checks.open_details(name)
    DetailsPage(logged_in_page).remove()

    expect(checks.row(name)).to_have_count(0)