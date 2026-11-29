# Reviewing a Mailroom pull request

What a reviewer checks, taken from AGENTS.md. The `checks` workflow already runs the tests, pyright
and `mailroom check`, so a reviewer spends their time on what no test can catch. Those rules come first.

When you raise a problem, name the rule it breaks.

## Rules no test can catch

1. **No real email addresses.** Every address in code, tests and data is at `@example.com`, or at `@resend.dev` for practice sends. The one exception is `sara.ali@gmail.com` in `data/new-signups.csv`, which is there to be rejected. No new address like it.
2. **No secrets.** No API key, token or password in code, tests, data, a commit message or the pull request. The key and the address come from the environment. Error messages never show the key.
3. **Expected answers don't change to make a test pass.** Compare the tests with `main`. If an expected answer changed, the pull request must say why, and the person who owns the answer must have agreed.
4. **Tests came first,** with one test per behavior, each named for what it checks. A new behavior with no test is a problem.
5. **One module per job, and only the commands module prints.** No `print(` outside `src/mailroom/commands.py`.
6. **Objects, not raw data.** Code passes `Subscriber` and `Issue` objects around. Column names in quotes appear only in the code that reads the CSV.
7. **Outside data goes through a model first:** CSV rows, and JSON read from a file.
8. **Today's date is read only on the command line.** The logic takes the run date as a parameter.
9. **No traceback for a user's mistake.** A missing file or wrong columns give one plain sentence and exit 2. Bad rows are reported with their row and field, and exit 1.
10. **Sending stays safe.** Only against localhost, only to practice recipients, with a limit on how many at once, an idempotency key on every send, and a retry only for no connection, a timeout, a 429 or a 5xx. Never a 4xx. Mailroom sends with httpx, not the resend SDK.
11. **The pull request shows its evidence:** the real output of `uv run pytest`, `uv run pyright` and `uv run mailroom check`, and a Risk section that says how to undo the change.

## Rules the checks catch (look only if the checks are red)

- The tests pass: `uv run pytest`.
- The types are clean: `uv run pyright`.
- Every issue in `issues/` passes `uv run mailroom check`.
