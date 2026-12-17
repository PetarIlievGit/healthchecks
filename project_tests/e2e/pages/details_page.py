class DetailsPage:
    def __init__(self, page):
        self.page = page
        self.pause_button = page.get_by_role("button", name="Pause")
        self.remove_button = page.get_by_role("button", name="Remove")
        self.confirm_remove_button = page.locator("#remove-check-modal").get_by_role("button", name="Remove")
        self.checks_link = page.get_by_role("link", name="Checks", exact=True)

    def pause(self):
        self.pause_button.click()

    def remove(self):
        self.remove_button.click()
        self.confirm_remove_button.click()

    def back_to_checks(self):
        self.checks_link.click()