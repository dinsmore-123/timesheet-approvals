# Timesheet approvals

Ari corrects a shift from 7½ hours to 8 while Sam has the old entry open.
Should Sam's approval count? I require Sam to review the new hours first.
Ari is also a manager, so the other important rule is that Ari can't sign
off on their own shift.

I built this small, AI-assisted demo from scratch to show two decisions
behind my work on [Team Hub](https://deevondinsmore.pages.dev/#team-hub),
an internal tool I deployed. All records are fictional. The example
contains no client code or data.

## Run it

From this folder, use Python 3 with SQLite support. I tested it on Python
3.12. Everything runs in memory with the standard library.

```sh
python -B approvals.py
python -B -m unittest -v
```

The first command prints the decisions below. The timestamp changes on
each run. The second runs seven tests.

```text
Ari (v2) blocked: You cannot approve your own time.
Lee (v2) blocked: Only a manager on this team can approve.
Sam (v1) blocked: Hours changed. Review the latest version.
<timestamp> UTC | Sam approved Ari's 480 minutes for 2026-05-04 (v2)
Edit blocked: Approved hours are locked.
```

## How the approval holds up

- **Before approval**, only the owner can save through the edit function.
  Each save checks the version the owner saw and increments it in one update.
- **At approval**, SQLite checks that the reviewer is another manager on
  the owner's team and that the submitted version is current.
- **After approval**, SQLite locks the entry and the approval together.
  The trail shows who approved which shift, the exact minutes, the version
  and the approval time in UTC.

I kept the scope to one shift and a record of successful approvals. The
demo assumes the app already knows who's signed in. A production system
would also need authentication, durable storage and a reviewed process for
correcting an approved shift.
