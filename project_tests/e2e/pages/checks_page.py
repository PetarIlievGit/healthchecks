import re


class ChecksPage:
    PERIOD_UNITS = {"minutes": "60", "hours": "3600", "days": "86400"}

    def __init__(self, page):
        self.page = page
        self.add_check_button = page.get_by_role("button", name="Add Check")
        self.name_input = page.get_by_role("textbox", name="Name")
        self.period_input = page.get_by_role("spinbutton", name="Period")
        self.period_unit = page.locator("#add-check-period-unit")
        self.save_button = page.get_by_role("button", name="Save")

    def add_check(self, name, period=1, unit="days"):
        self.add_check_button.click()
        self.name_input.fill(name)
        self.period_input.fill(str(period))
        self.period_unit.select_option(self.PERIOD_UNITS[unit])
        self.save_button.click()

    def row(self, name):
        return self.page.locator("tr", has_text=name)

    def ping_url(self, name, base_url):
        text = self.row(name).inner_text()
        uuid = re.search(r"/ping/\s*([0-9a-f-]{36})", text).group(1)
        return f"{base_url}/ping/{uuid}"
    
    def open_details(self, name):
        self.row(name).get_by_title("Show Details").click()