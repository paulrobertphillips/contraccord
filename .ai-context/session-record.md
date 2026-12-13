# Session record rules

**What this is about.** `.ai-context/SESSION.md` and each plan's Resume section, and their schema.

**Why it matters.** Every session reads the record first, and the suite checks SESSION.md by it.

**What is being done.** The schema, who writes it and when, and what about it is still unmeasured.

**Expected outcome.** A session resumes from the record without reading a plan whole.

## The session record

The session record is `.ai-context/SESSION.md` and each plan's Resume section, below. "Checkpoint"
means only the `/checkpoint` command. `.ai-context/SESSION.md` is where the work stands right
now, **across plans, one row each**. One screen, tracked, a **fixed schema**, and **edited in place
— never appended, and never rewritten whole**. A session record that grows is a second plan
file, and the point of it is that the cost of resuming stays flat no matter how long the project
runs. At most 40 lines, and no line outside a table longer than 100 characters, both limits the
suite checks; overflow belongs in the plan index, not here.

**The split.** SESSION.md holds the pointer; the plan's `index.md`, section **Resume**, holds the
detail. Nothing is held in both.

```
# Session record

Written: <YYYY-MM-DD HH:MM TZ> by <seat>. Reason: <slice close | milestone close | escalation | escalation ruled | failed deployment | agent deployed | on demand | plan close | plan drop | plan abandon | row write> (<what happened, optional>).

## Repo
Branch: <branch>   Suite: <N passed, measured at <sha> by <who> <when>>
Tree: <clean | dirty, and what>

## Active plans
| topic | host | open step | next action | written |
|:--|:--|:--|:--|:--|
| <kebab-topic> | <host> | <the open window's log step, then its state: see below> | <one imperative sentence> | <YYYY-MM-DD HH:MM> |

Resume one with `/resume-plan <topic>`. Its detail is in `tasks/<topic>/index.md`, section Resume.

## Active assessments
<None. | the table below>
| topic | host | direction status | next action | written |
|:--|:--|:--|:--|:--|
| <kebab-topic> | <host> | <open | approved> | <one imperative sentence> | <YYYY-MM-DD HH:MM> |

## Open (not tied to one plan)
Escalations: <none | E-numbers>
Owed by the owner: <none | list>
Parked: / Blocked: / Proof debt: <optional; work outside any plan>

## Deadline watch
<date> — <what>
```

- **The `Written:` line is one sentence,** replaced whole at every write: the time, the seat
  and the `Reason:`, with at most one parenthetical after the reason saying what happened. It
  carries no earlier occasion; those are in the commit log, and a plan's detail is in its
  Resume section. `escalation ruled` is the reason of the run after an escalation's ruling
  (`.claude/commands/checkpoint.md`, "Occasions").
- **A row is a topic-folder plan.** Work outside any such plan gets no row; what is live in it goes
  on the optional `Parked:`, `Blocked:` or `Proof debt:` lines.
- **The open step starts with the session-log step of the window that is open** (`.ai-context/routing.md`,
  "The session log"), as one token with no space (`m01s05`, never `m01 s05`), so that
  a `session` line can copy it. What follows it says where that window stands:
  - `plan drafted` or `plan sent back`: the root index, before `close plan`;
  - `mNNplan owed`, `mNNplan drafted` or `mNNplan sent back`: a milestone's `plan.md`, from the
    `close` before it (`close plan`, or the last milestone's `close mNN`) until `close mNNplan`;
  - `mNNsNN — <phase>`: the open slice. The phase is the last one the slice reached, in the words
    of `.ai-context/templates/plan.md`, "Slices", or `kickoff owed` before its kickoff is
    written. Inside a fix round, `fix round <n>, ` precedes it (`m01s03 — fix round 1, coder
    returned`). A closed slice is never the open step: at its close the row moves on;
  - `mNNsNN — go owed`: a verbatim slice before its go is recorded. It has no kickoff, so it never
    reads `kickoff owed`, and its later phases are the verbatim ones in
    `.ai-context/templates/plan.md`, "Slices";
  - `mNN — <state>`: the milestone-close review, from the last slice's close until the owner closes
    the milestone: `review owed`, `review returned` or `awaiting the owner's close`.
  - `stepNN — <state>`: a plan in the older `stepNN` layout, whose Step is a milestone
    (`.ai-context/templates/terminology.md`), in the plan's own words for its state.

  While an agent is out, `; <role> running` follows (`m01s05 — kickoff owed; planner running`).
  The first token also gives the altitude a resume reads at, as the cases of `.ai-context/loop.md`, "How much of a plan
  to read": `plan` or `mNNplan` is between milestones, `mNNsNN` is inside a milestone, and `mNN`
  is at a milestone boundary.
- **An Active assessments row is a topic folder with no plan written yet.** The section is the
  single line `None.` when it has no rows. When a row is written, moved and removed is under
  `.ai-context/routing.md`, "SESSION.md rows".
- **The Resume section** (in `index.md`): `Written: <time> on <host>`, `Last commit when written`
  (the HEAD read, never a self-reference), `Last closed`, `Agents`, plan-local owed items and
  escalations, and the `To resume, read only` / `Do not read` lines. The `Do not read` line never
  names what `.ai-context/loop.md`, "How much of a plan to read", lists for the record's altitude.
  It never repeats the next
  action or the open slice's phase, which live only in the SESSION.md row, and it has no altitude
  of its own: the row's open step gives it (above). A resume inside a milestone checks the row's
  phase against the slice's folder, where every phase can be read (`.ai-context/plans.md`, "Plans in `tasks/`", "Review
  files"); a disagreement is a stale record, reported and not corrected silently, unless the row
  says `; <role> running`, when a file beyond the row's phase is that agent's unverified output
  (below).
  - **`Agents`** names each agent a successor might need: its role, id and state, its `holds`
    note (what it has read), and the output it leaves (the path it writes to, or for a coder its
    commit). The state is `running`, `returned` or `failed`. An agent the harness reports
    `failed` (an API session limit, HTTP 429, observed 2026-10-14) leaves only what it had
    written to disk: the entry names that path and marks it unverified. A failed deployment is a
    stop (loop step 9), so its successor is deployed on the owner's go, a fresh agent briefed from the
    `holds` note and from that path, which it re-verifies against disk. After a `/clear`,
    an id that `ListAgents` cannot find is LOST: the id is gone, which says nothing about the
    agent (below).

**The two-writer gap, honestly.** Before 2026-10-08 the file was rewritten whole, so the last
writer won on everything. Now sessions on different plans write disjoint state: separate untracked
indexes, and different SESSION.md lines changed by Edit. **Still last-write-wins:** the global
`Written:` line, Repo, Open and Deadline watch, and any two sessions on the same plan. The Edit tool
is *believed* to refuse an edit to a file that changed since it was read; that is unmeasured.

**That 40 is a v1 value and there is now data against it.** Measured 2026-10-04 across the
file's first eight revisions, the line count rose monotonically every single time — 41, 42, 43, 47,
48, 52, 54, 56 — while the file was rewritten and never appended. So rewriting in place removes the
append path and nothing more; it does not make resume cost flat on its own. Dropping a DONE agent
row that owes nothing is the one discipline that helped, and it bought bytes rather than lines. The
target stands as the thing to aim at, as a fixed default written down before the data, which
measured data moves when there is enough of it.

It is written by `/checkpoint` at each of its occasions (`.claude/commands/checkpoint.md`,
"Occasions"), and by `/close-plan` when a topic ends
(`.claude/commands/close-plan.md`, "Occasions"). Of `/checkpoint`'s, the failed deployment matters
most, because it is exactly when the session is about to end involuntarily. SESSION.md, though not
the Resume section, is also written at every row write, which is not a `/checkpoint`: the routing
writes of `.ai-context/routing.md`, "SESSION.md rows". A row write's `Reason:` is `row write`.

**Typing `/checkpoint`.** A typed `/checkpoint` runs even though the editor's `/` menu lists no
project commands (measured 2026-10-08): autocomplete and resolution are separate paths, and only
autocomplete is missing. So the name has to be remembered rather than discovered.

**A `/checkpoint` mid-slice** stops at the slice's next safe point, not at its close. Which occasions stop is
`.claude/commands/checkpoint.md`, "Occasions". The
safe points are the arrows between a slice's phases (`.ai-context/templates/plan.md`, "Slices").
Finishing the slice could mean deploying a coder and a reviewer after the owner asked to stop, so the
command releases no new agent. The session finishes the phase it is in only where that needs no
new agent, such as recording a returned coder in `## Adjudication`. An agent already running is
waited for, never stopped and never duplicated. Its output lands on disk, the session record
is written at the phase it reaches, and only then does the report say it is safe to `/clear`.
- **If the session must end before the agent returns** (a limit, or the owner clearing anyway), the
  Resume section records it `running`, with its id, its `holds` note and its output, and the row
  says `; <role> running`.
- **Whether a background subagent survives a `/clear` is unmeasured.** Its id does not (below).
  A resume cannot tell a dead agent from a live one, whatever it finds on disk. Output it finds is
  treated as unverified, as a `failed` agent's is: the agent may still be writing it, or may have
  been cut off partway. Output it does not find means the agent is unaccounted for. Either way the
  resume deploys no agent and adjudicates nothing on its own: it reports what it found, and the owner's
  go, which every resume waits for, decides, knowing that a successor may duplicate a live agent.
  This holds whichever way the answer falls. Measuring it needs a `/clear` while a background agent
  runs, which only the owner can issue.
- A compaction can happen unasked, while the owner is away and an agent is running (idle
  auto-compaction). The record written at each agent deployment is what covers it: the agent's
  `Agents` entry, with its id, `holds` note and output, and `; <role> running` in the row
  (`.claude/commands/checkpoint.md`, "Occasions"). What the harness does to a running agent in
  that case, and whether the `SessionStart` hook fires after it, is unverified. One manual
  `/compact` has left a running coder still reporting to its session; an idle one has not been
  observed.

**Agent ids go in the plan's Resume section, with what each agent has already read.** The `holds`
note is what briefs the agent's successor, which is always a fresh deployment: no agent is
resumed. The id stays for tracing. This replaces a rule of 2026-10-01 that a resumed
reviewer was worth more than a fresh one; that rule priced the re-reading and not the context a
resumed agent carries into every call, and the reviewer became the top cost line. The `holds` half
was proven the same day: a reviewer died on a weekly limit, and what it
knew is what let a successor be briefed. Subagent ids also do not survive a `/clear` (measured
2026-10-08, "No transcript found"); whether the agent itself does is unmeasured (above).

**Why one file and not two.** A small current pointer plus a large hand-written narrative is two
copies of the same state, and they drift: the previous resume artifact spent fourteen days reading as
authoritative while its "current state" was stale. The history behind development principle 2 is that a second copy
of a protected path is what leaks (three leaks argued for it). One file,
rewritten, with its `Written:` line first so staleness is visible before anything else is read.
