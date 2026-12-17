class ChecksPage:
    def __init__(self, page):
        self.page = page
        self.add_check_button = page.get_by_role("button", name="Add Check")