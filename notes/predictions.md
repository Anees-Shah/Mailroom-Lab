# Predictions

> Note: steps 0 to 8 were written by Claude after those steps had been run, at my request.
> From step 9 on, I write each prediction myself before the run and never change it afterwards.

## Step 0 · The base

- Newsletter: **Kettlebird Tea's Steep Club**, a monthly box of three loose-leaf teas.
- Who it is for: the people who joined the Kettlebird Tea waitlist.

## Step 1 · Count your subscribers

- Total: **24** subscribers.
- Groups: **8** tea-curious, **8** gift-buyers, **8** daily-drinkers.

## Step 2 · Who is new, and when do we send?

- Run date: 2026-11-20. "The last 30 days" **includes** someone who joined on 2026-10-21 (both ends count).
- Joined in the last 30 days: **7**.
- First Monday of December 2026: **2026-12-07**. The send after that: **2027-01-04**.

## Step 3 · The 30th of February

- Yes, Mailroom will crash when it turns `2026-02-30` into a date.
- Last line of the error: `ValueError: day is out of range for month`.
- The function it names: `count_joined_since`. The error will not say which row it was.

## Step 4 · Real tests

- One test per behavior: **6** tests (24 in total, 8 per group, 7 in 30 days, 21 October counts, next send in December, next send moves into the next year).

## Step 5 · Is this subject line OK?

| Subject | Expected |
|---|---|
| `The Steep Club opens Monday` | no problems |
| `Your Steep Club box ships on Monday with new teas.` (50 characters) | no problems |
| `Your Steep Club box ships on Monday with fresh teas` (51 characters) | one problem: too long |
| an empty subject | one problem: empty |
| a subject of only spaces | one problem: empty |
| no Subject line at all | one problem: missing |

## Step 6 · The rest of the rules

| Case | Expected |
|---|---|
| `issues/issue-01.md` | no problems |
| a preview of 91 characters | one problem |
| no `{{first_name}}` in the body | one problem |
| two links, one of them `http://` | one problem |
| no footer, and no greeting | two problems |

## Step 7 · How long is an emoji?

- Skipped: I decided this one is not important for my project.

## Step 8 · One file per job

- Every test breaks when the code moves, because each one imports from `mailroom`, and the functions now live in `mailroom.subscribers` and `mailroom.checks`. Changing only the imports fixes them.
