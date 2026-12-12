# Ideas log

Append-only. The status key, the class key and the triage rubric are in
`.ai-context/ideas/rules.md`, which is their only definition.

### Index

| # | title | status | class | bundle | revisit when |
|:--|:--|:--|:--|:--|:--|
| 1 | Publication pass on `README.md` and `docs/contraccord.html`, then a shortlist of distinctive features | built | plan | — | — |
| 2 | A git branch per topic: created by `/formulate-plan`, merged to `main` and deleted by `/close-plan` | open | not triaged | — | — |
| 3 | A round of changes that make the template cheaper to run | open | plan | — | — |

## 1 · Publication pass on `README.md` and `docs/contraccord.html`, then a shortlist of distinctive features

**Raised:** the owner, 2026-12-03.
**Status:** built — topic publication-docs closed 2026-12-06
**Class:** plan. Approved by the owner, 2026-12-03, with the split between the two files reversed
from the recommendation: the README is the synopsis (what it is and is not, how it works in brief,
getting started, licence) and the page is the technical report. GitHub shows the `.html` as source,
per the owner; the repository is to say so.

## 2 · A git branch per topic: created by `/formulate-plan`, merged to `main` and deleted by `/close-plan`

**Raised:** the owner, 2026-12-04.
**Status:** open
**Class:** not triaged; `/assess-ideas` sets it.

**The idea.** Each topic's work happens on its own branch, named after the topic.
- `/formulate-plan` creates the branch from `main`.
- `/close-plan` merges the branch to `main`, then deletes it.
- Pushing stays the owner's.

**What prompted it.** On 2026-12-04 the checked-out branch was `m06-start-up`, left over from an
older topic, while `publication-docs` was in flight. The owner merged it to `main`. The strategist
deleted it and `m05-install-back` with `git branch -d`, after checking each had no commit missing
from `main`, and created `publication-docs` from `main` at `a22118d`. The owner then asked that
this become the habit for every new topic.

**Rejected alternative.** Creating the branch when a topic opens at `/assess-ideas`. The owner:
the steps before `/formulate-plan` "mainly queue future work"; `/formulate-plan` is the point at
which the owner is ready to begin work on the topic.

**Measured or read.**
- `.ai-context/session-record.md:30` already carries a `Branch:` line in the session record.
- No rule under `.ai-context/` creates or deletes branches today (Grep for "branch", 2026-12-04).

**Not yet known.**
- Whether `.claude/commands/` is protected surface. If it is, the owner approves the changed
  wording before it lands.
- What `/close-plan` does when the merge cannot fast-forward or conflicts. Until a rule says
  otherwise, that is a stop for the owner.
- What `/close-plan` does when it drops a topic rather than closing it normally. It may delete the
  branch unmerged, or keep it.

## 3 · A round of changes that make the template cheaper to run

**Raised:** the owner, 2026-12-12.
**Status:** open
**Class:** plan. Approved by the owner, 2026-12-12, with two rulings. A cost that keeps recurring
counts as a cost of delay for this idea only; the triage rubric is unchanged, and read as written it
would have given `record`. The startup reading list is also cut to `README.md` and `loop.md`, with
the other contract files opened when a step needs them; this was added after the recommendation was
written, so it is not in that file.

**The idea.** Cut what the development system costs to run. It starts from six changes found in an
installed project (its assessment of 2026-12-12: attribute cost to commands; gather `/checkpoint`'s
state in one call; shorten the command bodies; move the decision log out of `principles.md`; cap
what a subagent returns; keep `CLAUDE.md` small). The owner asked for that list to be widened with
other cheap changes of the same kind.
