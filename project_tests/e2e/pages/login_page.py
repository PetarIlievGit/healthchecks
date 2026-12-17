class LoginPage:
    def __init__(self, page, base_url):
        self.page = page
        self.url = f"{base_url}/accounts/login/"
        self.email = page.get_by_role("textbox", name="you@example.org")
        self.password = page.get_by_role("textbox", name="your password")

    def open(self):
        self.page.goto(self.url)

    def login(self, email, password):
        self.email.fill(email)
        self.password.fill(password)
        self.password.press("Enter")