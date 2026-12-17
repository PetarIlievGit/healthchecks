# Testing Healthchecks: E2E, API, Agentic and Mutation Testing

Project for the course Software Quality and Testing (FINKI).
Author: Petar Iliev

System under test: [Healthchecks](https://github.com/healthchecks/healthchecks), an open-source cron job monitoring service written in Python and Django.
All my test code is in this `project_tests` folder. The application code is unchanged.

## Testing types

| Type | Tools | Tests | Folder |
|---|---|---|---|
| End-to-end testing | pytest, Playwright, Page Object Model | 6 | `e2e/` |
| API testing | pytest, requests | 16 | `api/` |
| Agentic testing | Claude Code (headless), pytest-django, freezegun | 98 | `agentic/` |
| Mutation testing | my own mutation tester (ast, tokenize) | 35 mutants | `mutation/` |

## Structure

```
project_tests/
├── e2e/
│   ├── conftest.py            logs in once per session and reuses it in every test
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
│   ├── score_checker.py       grades the checker against known answers (Experiment 3)
│   ├── generated/             tests written by the agents (original, repaired, planted)
│   └── reports/               checker reviews (JSON)
├── mutation/
│   ├── mutation_test.py       mutation tester for get_status / get_grace_start
│   └── reports/               mutation results (JSON)
├── coverage/
│   ├── coverage_report.py     line and branch coverage of get_status / get_grace_start
│   └── reports/               coverage results (JSON)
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

`test_status_planted.py` contains 2 tests that fail on purpose (see Experiment 3).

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
| WEAK test fixed by hand | the timezone test now also checks the UTC offset |
| Mutation score, agent tests | 34/35 (97%), then 35/35 (100%) after I added one test |
| Mutation score, maintainers' test_check_model.py | 30/35 (86%) |

The maintainers also test this logic in other test files, so this comparison covers only one test file.

## Experiments

### Experiment 1: Does it help to tell the agent how to test?

I asked the same AI agent (Sonnet) to write tests in two ways:

- **Course prompt:** "write tests using input domain modeling and boundary values" (techniques from the course)
- **Plain prompt:** "write tests for these two functions" (nothing else)

Both test files then went through the same steps: the checker reviewed them, the generator fixed the wrong ones, and the mutation tester measured how many planted bugs they catch.

| | Course prompt | Plain prompt |
|---|---|---|
| Number of tests | 98 | 33 |
| Passed on the first try | 90 of 98 | 32 of 33 |
| Wrong tests (found by the checker) | 4 | 1 |
| Planted bugs caught (after fixing) | 34 of 35 | 34 of 35 |
| Bug that was missed | wrong default value (line 300) | wrong condition (line 324) |

What I found:

1. **Both caught 34 of 35 bugs, but not the same ones.** Each prompt missed a different bug. Together they catch all 35.
2. **The course technique found a bug the plain prompt missed.** The bug on line 324 only shows up when two things are combined: the type of check and its status. Input domain modeling says to combine characteristics like that, so the course prompt tested it. The plain prompt didn't.
3. **More tests also means more mistakes.** The course prompt wrote 3 times more tests and tried harder cases (schedules, timezones), so it got 4 wrong instead of 1. The checker found all of them.
4. **Limit of the experiment:** there are only 35 planted bugs, so both results are close to 100% and small differences can't be seen.

Commands:

```
python project_tests/agentic/generator.py sonnet plain
python project_tests/agentic/checker.py project_tests/agentic/generated/test_status_sonnet_plain.py haiku
python project_tests/agentic/repair.py project_tests/agentic/generated/test_status_sonnet_plain.py project_tests/agentic/reports/review_test_status_sonnet_plain_by_haiku.json sonnet
python project_tests/mutation/mutation_test.py project_tests/agentic/generated/test_status_sonnet_plain_repaired.py
```

### Experiment 2: Does a bigger model write better tests?

I ran the same pipeline with the course prompt, but with the smaller and cheaper model (Haiku) as the generator, and compared it with Sonnet.

| | Sonnet (course prompt) | Sonnet (plain prompt) | Haiku (course prompt) |
|---|---|---|---|
| Number of tests | 98 | 33 | 88 |
| Passed on the first try | 90 of 98 | 32 of 33 | 88 of 88 |
| Wrong tests (found by the checker) | 4 | 1 | 0 (1 weak) |
| Planted bugs caught (after fixing) | 34 of 35 | 34 of 35 | 34 of 35 |
| Bug that was missed | line 300 | line 324 | line 355 |

What I found:

1. **Every setup missed exactly one bug, and each missed a different one.** Combining the tests of any two setups catches all 35 bugs. Using several agents together works better than relying on one.
2. **The smaller model made no mistakes.** All of Haiku's tests passed on the first try. Sonnet tried harder cases (schedules, timezones) and got 4 wrong.
3. **Same result for much less.** Haiku is about 20 times cheaper per token and reached the same score.
4. **Limit of the experiment:** Haiku also reviewed its own tests here. A model may be less critical of tests written in its own style.

Commands:

```
python project_tests/agentic/generator.py haiku
python project_tests/agentic/checker.py project_tests/agentic/generated/test_status_haiku.py haiku
python project_tests/agentic/repair.py project_tests/agentic/generated/test_status_haiku.py project_tests/agentic/reports/review_test_status_haiku_by_haiku.json haiku
python project_tests/mutation/mutation_test.py project_tests/agentic/generated/test_status_haiku_repaired.py
```

### Experiment 3: Can I trust the checker?

An agent that checks tests can also make mistakes. To test the checker itself, I took the repaired Sonnet test file (all tests good) and secretly added 5 bad tests. I knew the right answer for each one in advance, so I could grade the checker like an exam.

| Planted test | What is wrong with it | Correct verdict |
|---|---|---|
| `test_new_check_is_reported_as_up` | a new check is "new", not "up" (test fails) | WRONG_EXPECTATION |
| `test_check_is_still_up_exactly_at_timeout` | exactly at the timeout the check is already "grace" (test fails) | WRONG_EXPECTATION |
| `test_status_after_long_silence` | accepts any status, so it can never fail | WEAK |
| `test_paused_check_stays_paused_after_timeout` | the name says paused, but it tests a normal check | WEAK |
| `test_grace_start_for_cron_check` | only checks that a value exists, not that it is correct | WEAK |

| | Checker: Haiku | Checker: Sonnet |
|---|---|---|
| Bad tests caught | 5 of 5 | 5 of 5 |
| Correct category | 5 of 5 | 5 of 5 |
| Good tests wrongly flagged | 0 of 26 | 0 of 26 |

What I found:

1. **The checker found all bad tests, including the hard ones.** Failing tests are easy to spot. The 3 weak tests pass, so only reading and understanding them reveals the problem, and the checker did that.
2. **The cheap model is enough for reviewing.** Haiku did as well as Sonnet.
3. **No false alarms.** None of the 26 good tests was called bad.
4. **Limit of the experiment:** only 5 planted tests, written by me and fairly clear. Subtler bad tests might not be caught.

Commands:

```
python project_tests/agentic/checker.py project_tests/agentic/generated/test_status_planted.py haiku
python project_tests/agentic/score_checker.py project_tests/agentic/reports/review_test_status_planted_by_haiku.json
python project_tests/agentic/checker.py project_tests/agentic/generated/test_status_planted.py sonnet
python project_tests/agentic/score_checker.py project_tests/agentic/reports/review_test_status_planted_by_sonnet.json
```

### Experiment 4: Does high coverage mean good tests?

Coverage shows how much of the code the tests actually run: which lines are executed, and whether every `if` is tested both ways (true and false), which is called branch coverage. I measured it only for the two tested functions, `get_status` and `get_grace_start`, for all four test sets.

| | Sonnet (course prompt) | Sonnet (plain prompt) | Haiku (course prompt) | Maintainers (`test_check_model.py`) |
|---|---|---|---|---|
| Lines run | 37 of 37 | 37 of 37 | 37 of 37 | 36 of 37 |
| Branches run | 22 of 22 | 22 of 22 | 22 of 22 | 20 of 22 |
| Planted bugs caught (Experiments 1 and 2) | 34 of 35 | 34 of 35 | 34 of 35 | 30 of 35 |

What I found:

1. **All three agent test sets run every line and every branch.** The maintainers' file misses one line (335) and two branches in `get_grace_start`: the case where a check has started a job and the earlier of the two times is returned.
2. **100% coverage is not enough.** Every agent test set runs 100% of the code but still misses one planted bug. Running a line is not the same as checking its result: a test can execute a line and never notice that it returns the wrong value.
3. **Coverage explains some of the maintainers' missed bugs, but not all.** Their 2 missed bugs on line 334 are in the branch they never run. Their other 3 missed bugs are in lines they do run, so coverage alone could not have found those gaps. Mutation testing did.
4. **Conclusion:** coverage shows which code is never tested. Mutation testing shows whether the tested code is checked properly. I needed both.

Commands:

```
python project_tests/coverage/coverage_report.py project_tests/agentic/generated/test_status_sonnet_repaired.py
python project_tests/coverage/coverage_report.py project_tests/agentic/generated/test_status_sonnet_plain_repaired.py
python project_tests/coverage/coverage_report.py project_tests/agentic/generated/test_status_haiku_repaired.py
python project_tests/coverage/coverage_report.py hc/api/tests/test_check_model.py
```

## Mapping to the course

| Course material | Where it is used |
|---|---|
| Input domain modeling, Base Choice Coverage (Ch. 6.4) | generator prompt: characteristics of get_status, Base Choice tests |
| Boundary values | agent tests (timeout, timeout + grace), API tests (60 and 31536000 limits) |
| JUnit parameterized tests, assertThrows | pytest.mark.parametrize, expected error codes |
| Mockito | freezegun / time-machine replace the system clock |
| Selenium: locators, waits, Page Object Model | Playwright E2E tests with page objects and auto-waiting |
| API testing with Postman | API tests written as code with requests |
| Graph coverage: edge and branch coverage (Exercises 4 and 5) | Experiment 4: line and branch coverage of get_status and get_grace_start |