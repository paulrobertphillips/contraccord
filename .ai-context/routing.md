# Topics and their records

**What this is about.** How a topic is routed from idea to plan, and the records of where it stands.

**Why it matters.** The commands read a topic's state from these records, so each is defined once.

**What is being done.** Direction approval, the session log, routing, rows and the ownership table.

**Expected outcome.** Where a topic stands, and who writes next, can be read from disk.

## Routing and records

**When it is created.** At loop step 2b, when feasibility starts. Never for an idea that has
only been floated, nor for one triage settled as `record`: that goes in `.ai-context/ideas/log.md`.

**What direction approval writes** (loop step 3). Defined here and nowhere else. The owner's decision on a 2c recommendation writes exactly this:
- **Approved as `plan`:** the class into the idea's `.ai-context/ideas/log.md` entry and index row; the
  `close assess` line; and then the topic's row in `.ai-context/SESSION.md`'s Active
  assessments table changed to direction status `approved`, next action `/formulate-plan <topic>`.
  It writes no `index.md`: the topic's first is its root index, which only `/formulate-plan`
  writes (`.ai-context/plans.md`, "Who writes it"). It writes no Active plans row: that waits until a plan is
  written (`.ai-context/routing.md`, "SESSION.md rows", below).
- **Approved as `bundle:<theme>` or `record`:** the class into `.ai-context/ideas/log.md` and the
  `close assess` line, and the topic's Active assessments row removed. With no `approved` row the
  topic reads "Decided, not a plan", so `/formulate-plan` refuses it by design. A bundle becomes a plan by being assessed again
  with the class `plan`.
- **Not taken forward** (status `rejected`, `research` or `deferred`): the status and its reason
  into the `.ai-context/ideas/log.md` entry and index row, the `close assess` line, and the topic's Active
  assessments row removed. No class (a rejected idea has none). The entry is the
  conclusion's only home, since the folder is untracked.
- **Settled by triage, with no folder:** the class, or the status and its reason, into
  `.ai-context/ideas/log.md`, and nothing else; there is no log to close.
- **Sent back:** nothing. The topic stays assessed and undecided, `assess/recommendation.md` as it
  was, and `/decide-direction <topic>` takes the decision when the owner is ready.

Every outcome that writes ends with one commit of its tracked writes (`.ai-context/ideas/log.md`, and
SESSION.md wherever a row changed), made after `close assess` is appended where there is a log. A
row written and left uncommitted is a stale session record.

The `approved` row, not the log, is what tells a topic approved as `plan` from one decided
otherwise: `close assess` reads the same for every class. The row is written after
`close assess`, so a session stopped between the two leaves a topic that reads "Decided, not a
plan", which `/formulate-plan` refuses, never one it would plan with the assessment window open.

**Who carries it out.** `/decide-direction <topic>`, for a topic assessed and undecided (`.ai-context/routing.md`, "Routing",
below): it decides from `assess/recommendation.md`, so an assessment cleared before the owner decides is
neither lost nor re-run.
`/assess-ideas` carries it out only for an idea triage settled with no folder. Both write what the
list above says and restate none of it.

**The session log.** One line per event, five space-separated fields:

```
<ISO-8601 timestamp with UTC offset> <event> <step> <session id, or -> <host>
2026-10-14T20:16:37-04:00 session m01s02 00000000-0000-4000-8000-000000000000 <host>
2026-10-14T21:05:00-04:00 close m01s02 - <host>
```

- **Events** are `session` and `close`. **Step** names the window a line belongs to, never a bare
  number. `NN` is zero-padded, as the folders are:

  | Step | `close` written when | Its window holds |
  |:--|:--|:--|
  | `assess` | The owner decides the direction (loop step 3) | the assessment |
  | `plan` | The owner approves the root index | the root index's drafting |
  | `mNNplan` (`m01plan`) | The owner approves that milestone's `plan.md` | that `plan.md`'s drafting |
  | `mNNsNN` (`m01s02`) | the slice closes (loop step 9): its review's APPROVE is adjudicated, or the owner declines or defers its fix round | its kickoff, coder, review and fix rounds |
  | `mNN` (`m01`) | The owner closes the milestone, after its milestone-close review | the milestone-close review's last run; an earlier run falls in the window of the fix slice that follows it |

  A plan in the older `stepNN` layout logged its step folder's name (`step05`, `step00b`) where a
  milestone plan logs an `mNN` name; those lines stay valid and are read as any other step. A
  back-filled `session` line whose step cannot be known says `backfill`; a `close` line never does.
- **`session`** is written at a session's first touch of the topic, with the id the SessionStart
  hook printed and the step of whatever is open then. A session that cannot see its id writes no
  line and says so. It never writes a placeholder: a made-up id is a fabricated value that looks
  like data, and whatever is computed from the log would count it as a real one.
- **`close`** is written at each boundary the table names, before that boundary's commit. Its id
  field is the closing session's id or `-`. **`close assess`** is written at the owner's direction
  decision, as `.ai-context/routing.md`, "What direction approval writes" defines. **`close plan`** and each **`close
  mNNplan`** are written by the session that receives the owner's approval: `close plan` before the
  first milestone's `plan.md` is drafted, `close mNNplan` before that milestone's first kickoff
  planner is released. A plan the owner drops at a milestone stop writes a `close` line too, as
  `.claude/commands/close-plan.md`, "Occasions", gives. A topic assessed again (a
  bundle, or a `research` or `deferred` idea coming back) gets a new `session assess` line. How the
  commands read the log ("decided", "planned") is under `.ai-context/routing.md`, "Routing" below.
- **A fix round is part of its slice, not a slice of its own.** It
  addresses what the slice left unaccounted for, so it has no folder, no `-fix` step name and no
  `close` line of its own. The slice's single `close` is written when the slice is finished: at its
  last review's adjudicated APPROVE, or when the owner declines or defers the fix round, never at an
  APPROVE while a fix is still recommended. Until then, the session record names the close as
  pending. The slice's window then holds the fix round's spend; writing the close early hands that
  spend to the next window. In a `stepNN` plan the same rule holds for its step.
- Lines are appended by Edit. A back-fill may land out of order; readers sort by timestamp first.
- **Windows are half-open, `[start, end)`.** The first starts at the earliest line, and window *k*
  ends at `close` *k*. Only `close` lines make windows; `session` lines only say which sessions
  belong to the topic. A slice or milestone closed without its `close` line has no window of its
  own, and its cost falls into the next one.

**Routing.** Defined here and nowhere else; the commands point here.

*Three kinds of work, three routes:*
- **A new idea** goes `/assess-ideas` → `/decide-direction` → `/formulate-plan`, and its milestones
  and slices then run under the loop. Direction approval comes before a plan is drafted.
- **A fix** addresses a gap between planning and implementation in one part of an active plan. It
  is a fix round of the open slice, adjudicated from that slice's review and released under
  loop step 9's gates; what a milestone-close review finds is fixed instead by a fix slice of that
  milestone (loop step 9). **A fix is not a direction:** `/assess-ideas`, `/decide-direction`
  and `/formulate-plan` never take one. A fix that reaches past its slice's Target files is not
  trivial (loop step 9, trigger 3): it goes to the owner, and the owner's ruling is recorded in the kickoff's
  `## Adjudication`, with `plan.md` amended only if its slice entry changes.
- **A separate issue found mid-plan** that needs its own assessment and plan is a new idea: its own
  topic, by the first route. **It does not impede the existing plan.** If the new work would change
  something the existing plan depends on, the architecture-strategist asks the owner; it never pauses the
  plan on its own.

**Small work** has no route of its own. Inside an active plan it comes in as a fix round
of the slice it belongs to, or as a new slice or milestone of that plan, which the
architecture-strategist proposes in that plan and the owner authorises (loop step 9,
the fix slice and trigger 1). Anything else is a new idea, by the first route above: triage
never routes an idea into an active plan.

**One exception, the owner's to invoke:** something that arises and needs addressing now may skip
assessment on the owner's direction, never on the architecture-strategist's. It enters through
`/formulate-plan <topic> <direction>` on a topic with no folder, as `.ai-context/routing.md`, "Opening a topic without
assessment" below defines. So does roadmap work the owner agrees to that was never logged
as an idea. An idea that already has a `.ai-context/ideas/log.md` entry is not "something that arises": it goes
back through `/assess-ideas`.

`/resume-plan` and `/checkpoint` protect context while an approved plan runs. Neither decides a
direction or writes a plan, and **`/decide-direction` with `/resume-plan` is never a route around
`/formulate-plan`**.

**Reading the log.** The direction is **decided** when the last `assess` line is `close assess`. The
topic is **planned** when the log has a `close plan`, or any line whose step names a milestone
(`m01plan`, `m01s02`, `m01`), with no `session assess` after it. The milestone half covers a plan
approved without its `close plan` being logged. A milestone line exists only once the root index
is approved, so it cannot misread an index the owner sent back. A topic in the older `stepNN`
layout is planned only by its `close plan` line. Missing `close plan` lines are never
back-filled: a back-filled `close` would invent a window boundary and move cost between windows,
and nothing that reads the log could tell the invented line from a recorded one.

*States, each with one handler.* Rows are read top to bottom and the first that matches is the
state. Every other command refuses, naming the state it found in this table and the handler the
table gives, and writes nothing before refusing.

| State | On disk under `tasks/<topic>/`, and the topic's SESSION.md row | Handler |
|:--|:--|:--|
| No folder | nothing | `/assess-ideas` for a new idea; `/formulate-plan <topic> <direction>` for a direction never logged as an idea, under `.ai-context/routing.md`, "Opening a topic without assessment". `/resume-plan` never routes here, and neither does `/formulate-plan` given a topic alone: each stops and reports |
| Approved, not planned | not planned; an Active assessments row saying `approved`, or `index.md` (a root index drafted or sent back) | `/formulate-plan <topic>` |
| Not assessed | folder; no `assess` line; no `index.md` | `/assess-ideas` |
| Assessed, no recommendation | last `assess` line is `session assess`; no `assess/recommendation.md` | `/assess-ideas`: the assessment was interrupted, and it resumes in the existing folder |
| Assessed, undecided | last `assess` line is `session assess`; `assess/recommendation.md` | `/decide-direction <topic>` |
| Decided, not a plan | decided; no `index.md` | `/assess-ideas` to assess it again, only when the idea that folder's `.ai-context/ideas/log.md` entry records is the one coming back (a bundle, or a `research` or `deferred` idea), renaming the old `assess/recommendation.md` to `recommendation_<date of its close assess line>.md` before appending `session assess`, so an interrupted re-assessment reads "Assessed, no recommendation" and never presents the old one as current; a different idea needs a new slug from the owner. Otherwise none: the conclusion is the idea's `.ai-context/ideas/log.md` entry |
| Planned | `index.md`; planned | `/resume-plan <topic>`; the open slice's fix rounds run inside it, and the next milestone's `plan.md` is written inside it |

"Approved, not planned" sits above "Not assessed" and "Decided, not a plan", which an approved
topic would otherwise match until its root index is written. It and "Planned" each say whether the
topic is planned, so neither takes the other's topic, whatever its `assess` lines say.

**Three cases the table's handler refuses.** Each is refused by
name, and nothing is written:
- **A root index written and not yet ruled on** (open step `plan drafted`) reads as "Approved, not
  planned", and `/formulate-plan` refuses it, because a re-run would overwrite the draft
  the owner is reading. The owner approves it or sends it back in session, and the session that receives the owner's
  ruling makes the writes `.ai-context/routing.md`, "The session log" and "SESSION.md rows" give it.
- **A planned topic with no Active plans row** is closed or dropped. `/resume-plan` reports that.
- **A planned topic whose open step is `stepNN`**, the older layout, has no resume altitude in
  `.ai-context/session-record.md`, "The session record". `/resume-plan` refuses it and quotes the row, and the owner says what to read.

**A plan the owner sent back.** A root index sent back has no `close plan` and no milestone line, so the
topic returns to `/formulate-plan`, whichever way it was opened. A milestone's `plan.md` sent back
leaves the topic planned, with no `close mNNplan`: the architecture-strategist redrafts it in
session (`.ai-context/plans.md`, "What a plan carries", "Who writes it").

**Opening a topic without assessment** (the owner's exception above). On "No
folder", `/formulate-plan` opens the topic only when all of these hold, and otherwise stops having
written nothing:
- the argument carries the owner's direction after the topic name. A topic name alone is the case below,
  and is refused, never opened;
- SESSION.md has no row for the topic in either table. A row naming another host is reported as
  "held on <host>"; a row naming this host is the missing-folder case below;
- `.ai-context/ideas/log.md` has no entry for it. An idea on record goes to `/assess-ideas`;
- it is not a fix to an active plan's slice, which is that slice's fix round.

**Then it asks before writing anything:** `Open new topic "<topic>" with direction "<the rest>"?`,
and waits for the owner's yes. Nothing checks the name against existing topics, so a mistyped topic
followed by a direction passes every condition above (`idea-asessment ...`, or `tighten the
reviewer brief` read as topic `tighten`). The confirmation is the guard, and the exception is
the owner's to invoke in any case.

On the owner's yes it first adds the topic's row to SESSION.md's Active assessments table
(direction status `approved`, next action `/formulate-plan <topic>`): the owner asking for the plan
is the direction approval, and a topic has no Active plans row until a plan is written. It
commits SESSION.md and nothing else: the row is what lets the other host's "held on
<host>" check see the topic, and only once it is committed and pulled. The commit
takes the whole file, so another plan's uncommitted in-place row edits go with it.
Only then does it log `session plan`, which creates the folder. It writes no `index.md`. Writing
the row before the folder means the topic never reads as "Not assessed": a session
stopped between the two leaves a row with no folder, which `/formulate-plan` and `/resume-plan`
refuse (`.ai-context/routing.md`, "A plan folder missing on this host"). From there the topic is "Approved, not
planned", and the root index is written in the same session. Until it is, the owner's direction is
held only in that session: if the session ends first, `/formulate-plan <topic>` finds no direction
on disk and asks for it again.

**SESSION.md rows** (Active assessments, then Active plans). An assessment is not a plan, and **a topic is under Active plans only once a
plan is written for it.** Until then its row is under Active assessments, with direction status
`open` until the owner rules and `approved` once the owner approves it as `plan` or opens it without
assessment. A topic with a folder has exactly one row, in one table, from the folder's creation
until its plan closes or it leaves without one, so the other host's "held on <host>" check sees it
throughout. Each row write commits SESSION.md and nothing else, except direction approval (`.ai-context/routing.md`, "What
direction approval writes"), which commits it with `.ai-context/ideas/log.md`. A `/checkpoint` or a
`/close-plan` commits what its occasion wrote (`.claude/commands/checkpoint.md`, "Commit";
`.claude/commands/close-plan.md`, "What to do").
- `/assess-ideas`, before it creates a folder, reports "held on <host>" and stops, writing nothing,
  if either table has a row for that topic naming another host. It adds the row (`open`, next
  action "finish the assessment: `/assess-ideas`") when it logs `session assess`, whether it
  created the folder or is re-assessing a "Decided, not a plan" topic, whose row direction approval
  removed. It changes the next action to `/decide-direction <topic>` when it writes
  `assess/recommendation.md`. An interrupted assessment resumed in its folder keeps the row it has,
  or adds it if it is missing.
- Direction approval sets the row to `approved`, or removes it, as `.ai-context/routing.md`, "What direction approval writes"
  says. `/formulate-plan` sets `approved` when it opens a topic without assessment.
- `/formulate-plan` **moves the row when the root index is written to disk**: in one commit it
  removes the Active assessments row and adds an Active plans row, open step `plan drafted`, next
  action the owner's approval of the index. A row still saying `/formulate-plan <topic>` after that
  would re-plan an unapproved plan.
- **A root index the owner sends back stays under Active plans**: it is still a written plan. The
  session that receives the send-back sets open step `plan sent back` and next action
  `/formulate-plan <topic>`, and commits SESSION.md alone. A re-run of `/formulate-plan` on a
  topic whose row is already under Active plans updates that row in place (`plan drafted`, the
  owner's approval) instead of moving it.
- **A milestone's `plan.md` changes the row in place**, since the row is already under Active
  plans. The session that writes `close plan` sets open
  step `mNNplan owed` for the first milestone, and `/checkpoint`'s milestone close sets it for the
  next one after a `close mNN` with milestones left (`.claude/commands/checkpoint.md`,
  "Occasions"); either way the next action is the owner's permission to formulate it. The
  architecture-strategist sets `mNNplan drafted` when it writes the file, next action the owner's
  approval, and `mNNplan sent back` when the owner sends it back, next action its redraft in session
  (`.ai-context/plans.md`, "What a plan carries", "Who writes it"). At `close mNNplan` the row reads the first slice's
  `kickoff owed`. Each change commits SESSION.md alone.
  If the milestone's first slice is verbatim, the row reads `go owed` at `close mNNplan` instead.

When the owner abandons a topic that is not yet planned, the session that receives the owner's ruling
runs `/close-plan <topic> plan abandon`, which says which topics it takes and makes its writes
(`.claude/commands/close-plan.md`, "Occasions"). Left in place, the topic's row would be picked up
by an empty `/resume-plan`, and once the folder is purged would block the name as the
missing-folder case. Every "held on <host>" check reads both tables; an empty
`/resume-plan` counts only Active plans, since an assessment is not resumed by it.

**When the owner drops a plan at a milestone stop**, the session
that receives the owner's ruling runs `/close-plan <topic> plan drop`, which says when a drop is
made and makes its writes (`.claude/commands/close-plan.md`, "Occasions"). Without them, an empty
`/resume-plan` would go on offering the plan as active.

**A plan folder missing on this host.** `/resume-plan`, and `/formulate-plan` given a topic name
with no direction, check both SESSION.md tables: a row naming another host is reported as "held on
<host>"; otherwise each reports that no folder exists here, quoting any row. Either way it stops,
and it never routes to `/assess-ideas` or opens a folder: a purged plan is the owner's to rule
on, not something to restart.

**The cost tool** estimates a plan's token cost per step, role and model at API list price, from
transcripts read at plan close (retention is 365 days), with Claude Code's own figure beside it as a
cross-check. Its output is numbers and token-shaped ids, never content. Only the
architecture-strategist runs it, under its definition. A coder or reviewer touches it only in a slice
that changes it.

**The cost trace** is one line in the commit that ends a plan, quoting `cost-summary.md`'s total. It is
the only part of a plan's cost record that reaches the repository.

**The ownership table.** Every artifact
and event a plan writes, with its one writer, what triggers the write, what must come before it,
and where the write is carried out. Where two commands write the same kind of thing, each on a
route of its own (`.ai-context/routing.md`, "Routing"), each route is its own row. A command runs in the
architecture-strategist's session, so its writes are that seat's; the row names the command because
that is where the write is defined. This table is the one statement of who writes what: a sentence
elsewhere that names a different writer is a finding against that sentence.

| Artifact or event | Writer | Trigger | Comes first | Carried out by | Rests on unmeasured behaviour |
|:--|:--|:--|:--|:--|:--|
| `tasks/<topic>/` and its `_ai_session_id.log`, for a new idea | `/assess-ideas` | feasibility starts (loop step 2b) | the topic's state read from `.ai-context/routing.md`, "Routing"; no row naming another host; the idea's ideas-log entry | `.claude/commands/assess-ideas.md`, step 4 | — |
| the same, for a topic opened without assessment | `/formulate-plan` | the owner's yes to `Open new topic` | the Active assessments row, committed | `.ai-context/routing.md`, "Opening a topic without assessment" | — |
| the root `index.md`, from its template, with its first Resume section | `/formulate-plan` | "Approved, not planned": an `approved` Active assessments row, or open step `plan sent back` | that row on this host; never at `plan drafted` | `.claude/commands/formulate-plan.md`, step 6 | — |
| `index.md` Status line, `approved <date>` | the architecture-strategist, in the session that receives the owner's approval of the root index | that approval | `close plan` | `.claude/commands/formulate-plan.md`, step 6 | — |
| `index.md` Status line, `closed <date>` | `/close-plan` | `plan close` | the last `close mNN` | `.claude/commands/close-plan.md`, "Occasions" | — |
| Milestone index: a milestone's cell `in flight <date>`, and the row of a milestone added after the original sequence | the architecture-strategist, in the session that receives the owner's approval of that milestone's `plan.md` (the row: when it writes that `plan.md`) | that approval | `close mNNplan` | this table | — |
| Milestone index: cell `complete <date>` | `/checkpoint`; at plan close, `/close-plan` | `milestone close` after the owner's close, and `plan close` | the milestone's `close mNN` | `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/close-plan.md`, "Occasions" | — |
| Milestone index: cells `dropped <date>`, with the owner's words as a cross-milestone decision | `/close-plan` | `plan drop` | the open window's `close` | `.claude/commands/close-plan.md`, "Occasions" | — |
| Cross-milestone decisions | the architecture-strategist; at a drop, `/close-plan` | each milestone close, as the template says, and `plan drop` | the owner's ruling | `.ai-context/templates/index.md`, "Cross-milestone decisions"; `.claude/commands/close-plan.md`, "Occasions" | — |
| Required next planning step | `/checkpoint`; at plan close, `/close-plan` (first written by `/formulate-plan` in the root index) | `milestone close` after the owner's close, and `plan close` | `close mNN` | `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/close-plan.md`, "Occasions" | — |
| `index.md` Deferred work: each still-open row of the milestone's Deferred or follow-on work, with its Disposition | `/checkpoint`; at plan close, `/close-plan` | `milestone close` after the owner's close, and `plan close` | `close mNN` | `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/close-plan.md`, "Occasions" | — |
| the Resume section | `/checkpoint` and `/close-plan` (first written by `/formulate-plan`, with the root index) | each of their occasions | the HEAD read in its step 2; `index.md` exists, never created | `.claude/commands/checkpoint.md`, step 4; `.claude/commands/close-plan.md`, step 4 | two sessions on one plan |
| `assess/recommendation.md` | `/assess-ideas` | the recommendation (loop step 2c), before it is presented | a topic folder | `.claude/commands/assess-ideas.md`, step 5 | — |
| `assess/recommendation_<date>.md`, the old recommendation renamed | `/assess-ideas` | re-assessing a "Decided, not a plan" topic, the same idea coming back | before `session assess` is appended | `.claude/commands/assess-ideas.md`, step 4 | — |
| `assess/impact_report.md` | `impact-analyst` | loop step 2b's 3-file rule, four or more code files | the brief names the folder | `.claude/agents/impact-analyst.md`, "Where artifacts go" | a subagent after `/clear` or after handing back |
| any other file an agent produces in a plan folder: probes, notes, mutation exports, a commit-message draft, the research-reviewer's report | the agent that produces it | its deployment | the brief names the folder; with none, the agent asks first | `.claude/agents/coder.md`, "Where artifacts go"; `.claude/agents/planner.md`, "Where artifacts go"; `.claude/agents/research-reviewer.md`, "Where artifacts go"; `.claude/agents/impact-analyst.md`, "Where artifacts go" | a subagent after `/clear` or after handing back |
| `mNN/plan.md` | the architecture-strategist, in session | the owner's permission to formulate it, at the milestone's boundary | the root index approved (M1), or the previous milestone closed | `.ai-context/plans.md`, "Who writes it" | — |
| `plan.md` Status line, `approved <date>` | the architecture-strategist, in the session that receives the owner's approval of that `plan.md` | that approval | `close mNNplan` | this table | — |
| `plan.md` Status line, `closed <date>` | `/checkpoint`; at plan close, `/close-plan` | `milestone close` after the owner's close, and `plan close` | `close mNN` | `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/close-plan.md`, "Occasions" | — |
| `plan.md` slice heading marked closed | `/checkpoint` | `slice close` | the review's APPROVE adjudicated, or the fix round declined or deferred | `.claude/commands/checkpoint.md`, "Occasions" | — |
| `plan.md` amended: a slice entry, a fix slice, a Deferred row | the architecture-strategist | a kickoff's gap, a milestone-close finding, a deferred fix slice | — | loop step 4; loop step 9 | — |
| `plan.md` `## Adjudication`: the milestone-close rulings, and each verbatim slice's go, coder's return and rulings | the architecture-strategist | the milestone-close review returns; for a verbatim slice, each event as it happens | — | `.ai-context/templates/plan.md`, "Adjudication"; `.ai-context/plans.md`, "The verbatim slice" | — |
| `mNN/sNN/kickoff.md` | `planner` | the slice's predecessors closed, and the planner released | the owner's approval of `plan.md`; a brief naming the slice and its folder | `.claude/agents/planner.md`, "What you write" | a subagent after `/clear` or after handing back |
| `kickoff.md` `## Adjudication`: rulings, the go, the coder's return | the architecture-strategist; a `/checkpoint` at a safe point records a return only if it is not yet recorded | the kickoff returns; the coder returns; a review is ruled | the kickoff's gaps and open items | `.ai-context/plans.md`, "Review files"; `.claude/commands/checkpoint.md`, step 3 | — |
| review files, slice and milestone-close | `reviewer` | the coder returns (slice); the last slice closes, and again after each fix slice (milestone) | the brief names the folder | `.claude/agents/reviewer.md`, "Where your files go"; `.ai-context/plans.md`, "Review files" | a subagent after `/clear` or after handing back |
| `cost-summary.md` | the `summary` tool, run by `/close-plan` | `plan close`; `plan drop` | the occasion's `close` line | `.claude/commands/close-plan.md`, "Occasions" | — |
| a `session` line | one procedure, `.claude/commands/resume-plan.md`, "Log the session", run by whichever of `/assess-ideas`, `/decide-direction`, `/formulate-plan` or `/resume-plan` is the session's first touch of the topic | the session's first touch | the topic's state checked; the id visible; on the route that opens a topic without assessment, the row committed first | `.claude/commands/resume-plan.md`, "Log the session" | two sessions appending; the id's visibility |
| a back-filled `session` line (`backfill`) | the architecture-strategist, and no command | a resume finds a session of the topic with no line | — | `.ai-context/routing.md`, "The session log" | two sessions appending |
| `close assess` | `/decide-direction` | the owner's direction decision | — | `.ai-context/routing.md`, "What direction approval writes" | two sessions appending |
| `close plan` | the architecture-strategist, in the session that receives the owner's approval of the root index | that approval | before the first milestone's `plan.md` is drafted | `.ai-context/routing.md`, "The session log"; `.claude/commands/formulate-plan.md`, step 6 | two sessions appending |
| `close mNNplan` | the architecture-strategist, in the session that receives the owner's approval of that `plan.md` | that approval | before the milestone's first planner is released | `.ai-context/routing.md`, "The session log" | two sessions appending |
| `close mNNsNN` | `/checkpoint` | `slice close` | not already in the log; before the Active plans row | `.claude/commands/checkpoint.md`, step 5 | two sessions appending |
| `close mNN`, every milestone including the last | `/checkpoint`; for the last, `/close-plan` | `milestone close` after the owner's close; `plan close` for the last | the owner closed it in this session; not already in the log | `.claude/commands/checkpoint.md`, step 5; `.claude/commands/close-plan.md`, "Occasions" | two sessions appending |
| a drop's `close` | `/close-plan` | `plan drop` | not already in the log | `.claude/commands/close-plan.md`, "Occasions" | two sessions appending |
| an ideas-log entry and its index row, for an idea raised straight into an assessment | `/assess-ideas` | it is about to create the folder for an idea the ideas-log index does not list | before the folder | `.claude/commands/assess-ideas.md`, step 4 | — |
| an ideas-log entry and its index row, for an idea triage settled with no folder | `/assess-ideas` | the owner agrees the triage | — | `.ai-context/routing.md`, "What direction approval writes" | — |
| any other ideas-log entry and its index row (an item that outlives its plan, a prioritisation session) | the architecture-strategist | the item is recorded | — | `.claude/agents/architecture-strategist.md`, "Role boundaries" | — |
| an idea's class or status into its entry and index row, `close assess`, the Active assessments row set `approved` or removed, and their one commit, for an assessed topic | `/decide-direction` | the owner's decision | state "Assessed, undecided"; `close assess` before the row | `.ai-context/routing.md`, "What direction approval writes" | — |
| an idea's class or status into its entry and index row, and the commit, for an idea triage settled with no folder | `/assess-ideas` | the owner's agreement | — | `.ai-context/routing.md`, "What direction approval writes" | — |
| an idea's status `built`, with its pointer (its roadmap entry, or for development-system work `built — topic <topic> closed <date>`), in its entry and index row | `/close-plan` | `plan close`, where the topic came from an idea | the last `close mNN` | `.claude/commands/close-plan.md`, "Occasions"; `.ai-context/ideas/rules.md`, "Status key" | — |
| an idea's status `built`, for an idea built inside another topic's plan, with its pointer (its roadmap entry, or for development-system work `built — topic <topic> <its slice or milestone> closed <date>`), in its entry and index row | the architecture-strategist | the slice or milestone its status names as having taken it in closes | that slice's `close mNNsNN`, or that milestone's `close mNN` | this table; `.ai-context/ideas/rules.md`, "Status key" | — |
| `.ai-context/open-work.md` rows: added, moved between tables, closed | the architecture-strategist; at plan close, `/close-plan` | `plan close` (each still-open Deferred work row, added); an item's work done (closed); what it waits on changes (moved); any other item a plan leaves open that the plan's Deferred work does not hold (added) | — | `.claude/commands/close-plan.md`, "Occasions"; this table | — |
| a decision-log row in `.ai-context/principles/log.md`, and the Status of the row it replaces | the architecture-strategist | each decision, whoever makes it | the decision; the log searched for a row it replaces | `.ai-context/development-principles.md`, "Principle and decision key" | — |
| SESSION.md `Written:` line and its `Reason:` | `/checkpoint` and `/close-plan` (the occasion), and the writer of each row write (`row write`) | each occasion; each row write | the time and commit read first | `.ai-context/session-record.md`, "The session record" | last write wins (`.ai-context/session-record.md`, "The two-writer gap, honestly") |
| SESSION.md Repo, Open and Deadline watch | `/checkpoint` and `/close-plan` | each of their occasions, only where a line changed | the state gathered first (`.claude/commands/checkpoint.md`, step 2) | `.claude/commands/checkpoint.md`, step 6; `.claude/commands/close-plan.md`, step 6 | last write wins |
| SESSION.md Open line `Record review owed`, added | `/close-plan` | `plan close`, when no Active plans row is left once the topic's is removed | the topic's Active plans row removed | `.claude/commands/close-plan.md`, "Occasions" | last write wins |
| SESSION.md Open line `Record review owed`, removed, and its commit (SESSION.md alone) | `/assess-ideas` | the `record` review it runs | the review's outcomes shown | `.claude/commands/assess-ideas.md`, step 3 | last write wins |
| an Active assessments row added, for a new idea | `/assess-ideas` | it logs `session assess` | no row for the topic naming another host | `.claude/commands/assess-ideas.md`, step 4 | — |
| an Active assessments row added, `approved`, for a topic opened without assessment | `/formulate-plan` | the owner's yes to `Open new topic` | the conditions of `.ai-context/routing.md`, "Opening a topic without assessment" | `.ai-context/routing.md`, "Opening a topic without assessment" | — |
| the Active assessments row's next action set to `/decide-direction <topic>` | `/assess-ideas` | it writes the recommendation | `assess/recommendation.md` | `.claude/commands/assess-ideas.md`, step 5 | — |
| the Active plans row removed, at plan close | `/close-plan` | `plan close` | the last `close mNN` | `.claude/commands/close-plan.md`, "Occasions" | — |
| the Active plans row removed, at a drop | `/close-plan` | `plan drop` | the close line, the Milestone index marks, the `summary` | `.claude/commands/close-plan.md`, "Occasions" | — |
| an Active plans row added, the Active assessments row removed, in one commit; or, after a send-back, the Active plans row updated to `plan drafted` | `/formulate-plan` | the root index is on disk | the root `index.md` | `.claude/commands/formulate-plan.md`, step 6 | — |
| the Active plans row's open step and next action, at a ruling on a plan document: `plan sent back`; `m01plan owed` at `close plan`; `mNNplan drafted`; `mNNplan sent back`; `kickoff owed` or `go owed` at `close mNNplan` | the architecture-strategist, in the session that receives the ruling or writes the `plan.md` | the ruling, or the `plan.md` written | the ruling's close line, where it has one | `.ai-context/routing.md`, "SESSION.md rows" | two sessions on one plan |
| the Active plans row's open step and next action at a `/checkpoint` occasion: a slice's phases, `mNN — <state>`, `mNNplan owed` after a `close mNN` with milestones left, `; <role> running` | `/checkpoint` | each occasion | the occasion's close line first (`.claude/commands/checkpoint.md`, step 5) | `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/checkpoint.md`, step 6 | two sessions on one plan |
| the commit of a row write (SESSION.md alone, except as the direction-approval rows say) | the writer of that row write, on its route | each row write | the row write's close line, where it has one | `.ai-context/routing.md`, "SESSION.md rows" | — |
| the commit of a `/checkpoint` | `/checkpoint` | each occasion | the occasion's writes | `.claude/commands/checkpoint.md`, step 8 | — |
| the plan-closing commit, with the cost line | `/close-plan` | `plan close` | the last `close mNN` and the `summary` run | `.claude/commands/close-plan.md`, "What to do"; `.ai-context/routing.md`, "The cost trace" | — |
| the abandonment or drop commit: SESSION.md, with the owner's ruling in the ideas-log entry where the topic was assessed | `/close-plan` | `plan abandon`; `plan drop` | the row removed (and for a drop, the Milestone index marks, the drop's `close` and the `summary`) | `.claude/commands/close-plan.md`, "Occasions" and "What to do" | — |
| a coder's slice commit | `coder` | the suite run and the mutations run | the go recorded | `.claude/agents/coder.md`, "How to work" | — |
| the architecture-strategist's document commits | the architecture-strategist | a piece of document work complete, and the points the contract's files and the commands name | — | `.claude/agents/architecture-strategist.md`, "Working rules this definition must carry" | — |
| the session record as a whole (SESSION.md and the Resume section) | `/checkpoint`; when a topic ends, `/close-plan` | each of their occasions | — | `.ai-context/session-record.md`, "The session record"; `.claude/commands/checkpoint.md`, "Occasions"; `.claude/commands/close-plan.md`, "Occasions" | two sessions on one plan |

A row marked in the last column depends on tool behaviour no tracked file records a measurement of:
two sessions editing one file by Edit (`.ai-context/session-record.md`, "The two-writer gap, honestly"), whether the hook's
session id is visible at a session's first touch, and whether a background subagent outlives a
`/clear` or acts after handing back (`.ai-context/session-record.md`, "A `/checkpoint` mid-slice").
