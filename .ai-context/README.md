# Development agents

The agents that **build this codebase**, not any agents the project itself runs; the names can
overlap.

The development system's governing principle:

> Every use of AI is subject to measurement against a human-annotated ground
> truth, is verified by benchmarks that run locally and reproducibly without AI,
> and is removable when the measurement stops justifying it.

## The contract's files

This file is the entry to the development contract. Each section of the contract is in one file
only, and each agent definition names the files its role reads. The `research-reviewer` reads
`CLAUDE.md` and no file of the contract.

| File and its sections | Read by |
|:--|:--|
| `.ai-context/README.md`, "The contract's files", "What that means on the development side", "The roster", "The protected surface", "Four standing constraints on proving a protection" and "Where this is deliberately thin" | the architecture-strategist, `planner`, `coder`, `reviewer` and `impact-analyst` |
| `.ai-context/loop.md`, "The loop" and "How much of a plan to read" | the architecture-strategist, `planner`, `coder` and `reviewer`, and the commands that cite it |
| `.ai-context/plans.md`, "Plans in `tasks/`" | `planner`, `coder` and `reviewer`; the architecture-strategist before the steps its definition names; and the commands that cite it |
| `.ai-context/routing.md`, "Routing and records" | the architecture-strategist before the steps its definition names, and the commands that cite it |
| `.ai-context/session-record.md`, "The session record" | the architecture-strategist before the steps its definition names, and the commands that cite it |
| `.ai-context/development-principles.md`, "The principles", "Principle and decision key" and "When a decision goes to the owner" | the architecture-strategist, and any role a citation sends there |
| `.ai-context/principles/rules.md`, "How they are used" and "The principles" | the architecture-strategist, `planner`, `coder` and `reviewer`; where it does not exist, the principles in the older `principles.md` in `.ai-context/` |
| `.ai-context/principles/log.md`, "Decision log" and "Principle changes" | searched, never loaded whole, by the architecture-strategist, `planner`, `coder` and `reviewer`; in the older `principles.md` it is a section |

## What that means on the development side

| Principle | Here |
|:--|:--|
| Benchmarking is AI-free | **The test suite is the ground truth.** It runs locally, deterministically, with no model in the loop. No agent may weaken a test to make a change pass. |
| No AI validates its own output | The reviewer is never the coder. A diff is audited by an agent that did not write it. |
| Cross-vendor audit before a human | Only one vendor is available here, so the substitute is **information asymmetry**: the reviewer receives the diff, the plan, and the invariants — not the coder's reasoning. It audits the artifact, not the argument. |
| Fails closed | A failing suite blocks the change. There is no path where a test is adjusted to accommodate code. |
| Rejections are logged, never swallowed | A rejected plan or diff is recorded with its reason. |
| Every decision flows through the owner | Plans are approved before execution. The protected surface below needs explicit sign-off, every time. |

## The roster

| Agent | Job | Decides? |
|:--|:--|:--|
| **The owner** (`CLAUDE.md`, "Project parameters") | Direction, priorities, approval | **Yes — the only one** |
| `architecture-strategist` (the main session, via the `agent` setting; never spawned) | Strategise, write the plan, adjudicate disagreements, own the spec | No |
| `planner` | Harden one slice of an approved milestone plan into its `kickoff.md`: file-level scope, verification, the mutation set | No |
| `coder` | Execute exactly one slice against its `kickoff.md`: code plus tests | No |
| `reviewer` | Audit a diff against the plan and the invariants, independently | No |
| `research-reviewer` | Survey external sources when a decision needs outside evidence | No |
| `impact-analyst` | Measure what an idea would touch before it is planned: files, invariants, protected surface, tests, size | No |

**There is deliberately no separate orchestrator.** In this setup the main
session *is* the orchestrator — it holds the context, spawns the others, and
answers to the owner. A separate one would re-derive that context without adding capability.

**The architecture-strategist's boundaries live in `.claude/agents/architecture-strategist.md`, and only there** — what it may touch and the measuring rule. There is one copy (development principle 2).

**A coder mutates a copy, never the tree**: a `git archive` export, or a patch
through a pytest plugin. Development principle 2 has coders run each named mutation before committing, and a
stall or a limit mid-mutation on the real file leaves a half-mutated working tree, possibly a
weakened protection. Briefs must say so.

**Model assignments.** `architecture-strategist` on **Opus**, as the main session. `planner` on
**Opus**: it runs once per slice that has a kickoff, and that slice's coder and
review runs inherit its mistakes. `research-reviewer` on **Opus**. `coder` on
**Sonnet**: it runs once or more per slice, so that is where the token volume is,
and kickoffs and verbatim entries must be precise enough that a coder never
improvises. `reviewer` and `impact-analyst` on **Sonnet**, with their
instructions unchanged: the controls stay as they are, and the reviewer still
re-runs the suite and the mutations itself. **All six definitions set
`effort: medium`** in their frontmatter. Whether it applies to the main session,
which the `agent` setting starts rather than a deployment, is not measured.
**A milestone-close review runs on Opus**: its brief passes `model: opus` on the
deployment, so a stronger model checks the sum of each milestone's work. Slice
reviews run on the definition's model.

## The protected surface

A `coder` may not change any of the following without the owner's explicit approval
in the request. The guard is a named boundary, not a judgement call.

- `.ai-context/tools/APPROVED.md` — the only list of tools the architecture-strategist may run; may not be edited; entries need the owner.
- `.ai-context/project.json` — the project's settings. The strategist edit guard reads the
  project's list of documents from it, so adding an entry would open that file or folder to the
  strategist. Owner-only. The guard refuses the strategist's edits to it by a name written in
  the guard. It checks that name before reading the file, so a broken or emptied file cannot
  unlock it.
- `.claude/agents/*.md` — every agent definition. The owner's.
- Any test whose docstring states an invariant
- Everything `CLAUDE.md`, "This project's protected files" lists. That list is part of this one.

Adding a test is always allowed. Weakening, skipping, or deleting one is not.

**This repo's rules beat a generic harness hint.** Where an automated suggestion conflicts with
`CLAUDE.md`, the plan, or the brief, follow the repo and say so in the hand-back.

## Four standing constraints on proving a protection

Written by a reviewer of one earlier plan and **paid for by nine consecutive steps that each
shipped with a clause nobody had mutated.** They are not style advice, and each keeps its measured
example because stripped of the example that is exactly how they read.

1. **Mutate one clause at a time, and prove the mutation is expressible at all.** The worst defect
   in one of those steps was a test that **could not fail** — needle and haystack were in different
   representations, because a string's *value* holds single backslashes while its *source text*
   holds doubled ones. It was masked because the companion clause was mutated in the same breath.
   **For each named mutation, report which assertion failed and on what value**, not merely that
   the right test failed: a reviewer's own retype attempt once failed two tests for an incidental
   reason — an unescaped backslash corrupting a string — which reads exactly like success.
2. **Ask of every fixture whether it reads ambient state.** A profile variable in the environment
   produced the suite's first environment-dependent test, inside a one-line pin, and it would have
   turned the production host's suite red. Care, not enforcement.
3. **Extend the exact body pins; do not add substring assertions beside them.** Three layout
   mutations survived until exact pins existed, and **every new `if` in a body needs its own call
   in the pin**. The blind spot was structural: a fixture that only ever exercises one branch makes
   the other branch unpinnable from any test built on it.
4. **Sweep for the claim, not the keyword.** Two false docstrings escaped a sweep of the word
   `attach` because one contained neither `attach` nor `excerpt`.

These are what a plan's mutation set is enumerated against. Development principle 2 has a step name the change
that must break a test; standing constraint 1 is why a multi-clause predicate needs one mutation **per
clause** rather than one for the predicate.

**The test for standing constraint 1 — would a *different* defect in the same clause
produce the same failure?** If yes, the mutation is uninformative however red it looks. That is what
made the backslash case above and a later `keys: None` crash read as success: both failed for a
reason unrelated to the clause under test, so a genuine defect in that clause would have failed the
same way and nobody could have told the two apart. If no, the evidence is real even when its shape
is a raise rather than an assertion — a test whose stated contract is *"does not raise"* can only
ever fail by raising, and demanding an assertion-shaped failure there is asking for a proof that
does not exist. Written by a reviewer after a coder correctly
reported a raise-shaped failure and then undersold it.

**And the cost of getting clause-counting wrong, measured twice on the same predicate.** One
step shipped `isinstance(item, (list, tuple)) and len(item) == 2` with both halves dropped in a
single mutation. Removing only the `isinstance` half left all 731 tests green — and unpinned, that
half does not merely fail to skip a malformed record, it **fabricates a plausible one**: the
two-character string `"ab"` unpacks into the key pair `('a', 'b')`. Both existing fixtures were
decided by the `len` half, so no test could see it. It cost one reviewer round and one coder round
to close, against a few lines had the clause been enumerated when the plan was written. **A
predicate containing `and` or `or` is at least two clauses; count them at plan time.**

## Where this is deliberately thin

Started small on purpose. Things not built until they earn their place:

- no separate orchestrator (see above)
- no cross-vendor audit — unavailable; substituted with information asymmetry
- no automated plan storage: plans live in `tasks/`, untracked, and the trace is the commit line
  (`.ai-context/plans.md`, "Plans in `tasks/`"). Session state lives in `.ai-context/SESSION.md`,
  not the conversation or a separate notes file (`.ai-context/session-record.md`, "The session record").
- token cost is estimated per step at plan close. Agent performance is still not measured. If this
  loop is worth keeping, that will
  become measurable the same way everything else here did — by counting what it
  caught and what it missed.
- no mode switch at plan close: the architecture-strategist may run the cost tool's `summary`
  command in auto mode. Manual mode is needed only when a change to `summary` needs testing that
  could affect its permissions. The accepted cost is that in auto mode the harness may not enforce
  the approved-tools list, so the list then rests on the architecture-strategist's definition and on
  `tests/test_approved_tools.py`, which checks the settings against the list. Whether allow entries
  bind in auto mode is unmeasured. Rejected: a line in the definition requiring manual mode at each
  plan close, because it adds a mode switch at every close for a command that only reads
  transcripts and writes one file in the plan's folder.
