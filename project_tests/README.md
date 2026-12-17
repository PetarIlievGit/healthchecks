# Testing Healthchecks: E2E, API, Agentic and Mutation Testing

Project for the course Software Quality and Testing (FINKI).
Author: Petar Iliev

System under test: [Healthchecks](https://github.com/healthchecks/healthchecks), an open-source cron job monitoring service written in Python and Django.
All test code is in this `project_tests` folder. The application code is unchanged.

## Testing types

| Type | Tools | Tests | Folder |
|---|---|---|---|
| End-to-end testing | pytest, Playwright, Page Object Model | 6 | `e2e/` |
| API testing | pytest, requests | 16 | `api/` |
| Agentic testing | Claude Code (headless), pytest-django, freezegun | 98 | `agentic/` |
| Mutation testing | custom mutation tester (ast, tokenize) | 35 mutants | `mutation/` |

## Structure

```
project_tests/
├── e2e/
│   ├── conftest.py            login once per session, reuse it in every test
│   ├── pages/                 Page Object Model: login, checks list, check details
│   ├── test_login.py          valid and invalid login
│   └── test_checks.py         add + ping -> up, fail -> down, pause, remove
├── api/
│   ├── conftest.py            API key header, fixture that creates and deletes a check
│   └── test_api.py            lifecycle, error codes, boundary values
├── agentic/
│   ├── generator.py           agent that writes tests for Check.get_status / get_grace_start
│   ├── checker.py             agent that reviews the generated tests
│   ├── repair.py              generator fixes the tests the checker flagged
│   ├── generated/             tests written by the agent (original and repaired)
│   └── reports/               checker reviews (JSON)
├── mutation/
│   ├── mutation_test.py       mutation tester for get_status / get_grace_start
│   └── reports/               mutation results (JSON)
└── requirements.txt
```

## Setup (Windows, PowerShell)

```
git clone https://github.com/PetarIlievGit/healthchecks.git
cd healthchecks
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r project_tests/requirements.txt
playwright install chromium

$env:DEBUG="True"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The E2E tests expect the user `admin@test.com` with the password `admin`.
For the API tests, create an API key in the app (Settings > API Access) and set it:

```
$env:HC_API_KEY="your-key"
```

## Running the tests

The server must be running for the E2E and API tests.

```
pytest project_tests/e2e --headed --slowmo 500
pytest project_tests/api -v
pytest project_tests/agentic/generated -v
```

Agentic pipeline (needs Claude Code installed and logged in):

```
python project_tests/agentic/generator.py sonnet
python project_tests/agentic/checker.py project_tests/agentic/generated/test_status_sonnet.py haiku
python project_tests/agentic/repair.py project_tests/agentic/generated/test_status_sonnet.py project_tests/agentic/reports/review_test_status_sonnet_by_haiku.json sonnet
```

Mutation testing:

```
python project_tests/mutation/mutation_test.py project_tests/agentic/generated/test_status_sonnet_repaired.py
python project_tests/mutation/mutation_test.py hc/api/tests/test_check_model.py
```

## Results

| Step | Result |
|---|---|
| E2E tests | 6 / 6 passed |
| API tests | 16 / 16 passed |
| Generated tests, first run | 98 tests: 90 passed, 8 failed (4 test functions with wrong cron/timezone expectations) |
| Checker review | 21 VALID, 4 WRONG_EXPECTATION (the same 4 functions) |
| After repair | 98 / 98 passed; checker: 24 VALID, 1 WEAK |
| WEAK test fixed by hand | timezone test now also asserts the UTC offset |
| Mutation score, agent tests | 34/35 (97%), then 35/35 (100%) after one added test |
| Mutation score, maintainers' test_check_model.py | 30/35 (86%) |

The maintainers also test this logic in other test files, so the comparison covers only one test file.

## Mapping to the course

| Course material | Where it is used |
|---|---|
| Input domain modeling, Base Choice Coverage (Ch. 6.4) | generator prompt: characteristics of get_status, Base Choice tests |
| Boundary values | agent tests (timeout, timeout + grace), API tests (60 and 31536000 limits) |
| JUnit parameterized tests, assertThrows | pytest.mark.parametrize, expected error codes |
| Mockito | freezegun / time-machine replace the system clock |
| Selenium: locators, waits, Page Object Model | Playwright E2E tests with page objects and auto-waiting |
| API testing with Postman | API tests written as code with requests |

New tools not covered in the course: pytest, Playwright, pytest-django, freezegun, Claude Code agents, mutation testing.