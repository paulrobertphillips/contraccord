# The development loop

**What this is about.** How a change goes from the owner's direction to a reviewed commit.

**Why it matters.** Each step names the role that acts and each stop the owner keeps.

**What is being done.** The nine steps, with the owner's gates and the escalation triggers in step
9, then how much of a plan each seat reads.

**Expected outcome.** A role finds here every step it acts in.

## The loop

1. **The owner sets direction.** A goal, a problem, or a priority.
2. **architecture-strategist strategises** — proposes an approach, names the tradeoffs,
   disagrees where it disagrees. Output is a recommendation, not a change.
   Routine choices inside an approved direction are decided under
   `.ai-context/development-principles.md` and `.ai-context/principles/rules.md`, and logged in `.ai-context/principles/log.md`, "Decision log"; only what loop step 9's trigger 4 names goes to
   the owner, and inside a milestone every escalation trigger there.
   A planner resolves routine questions the same way instead of
   listing every one.

   When the direction is a new idea, loop step 2 runs in three parts:

   - **2a. Triage.** The architecture-strategist classes the idea from documents alone, using the
     triage rubric in `.ai-context/ideas/rules.md`, which is its only definition. What the owner's
     agreement writes is under `.ai-context/routing.md`, "What direction approval writes". An idea the
     rubric's invariant check catches goes to `research` and to the owner. An idea triage settles as
     `record` stops here, with no topic folder.
   - **2b. Feasibility.** Sized by **the 3-file rule**, defined here and nowhere else:
     - *A code file* is any file under the code directories (`CLAUDE.md`, "Project parameters"),
       under `.ai-context/tools/`, or `.claude/settings*.json`. Documents outside these directories,
       prompts and agent definitions do not count.
     - *The count* is made from the code map (`CLAUDE.md`, "Project parameters") plus Grep and
       Glob for file names. No file is opened to count it, so it is an estimate and can undercount.
     - *Three or fewer:* the architecture-strategist assesses inline. *Four or more:* it deploys
       `impact-analyst`, whose brief names what `.claude/agents/impact-analyst.md`, "What you receive" lists.
     - *The stop rule:* an inline assessment that finds it needs a fourth file stops reading and
       deploys the analyst, as a brief needing a second slice's kickoff is wrongly scoped (`.ai-context/loop.md`, "How
       much of a plan to read").

     `research-reviewer` is deployed here when the idea depends on evidence outside the repo, and
     anywhere else in loop step 2 a decision needs outside evidence. The analyst lists outside
     questions and hands them back unanswered; neither agent recommends whether to proceed.
     **Inside an assessment the owner has started, neither deployment needs a separate go**; the
     assessment waits at 2c regardless.
   - **2c. Recommendation.** Proceed, bundle, or record, with the report's size and the class it
     confirms or changes (the class is provisional until the report). It shows every check and
     rating, not just the label. Then it waits for loop step 3.
3. **The owner approves the direction.** For an assessed idea, `/decide-direction <topic>` takes the
   decision; what it writes is defined once, under `.ai-context/routing.md`, "What direction approval
   writes". A fix inside an active plan is not a direction (`.ai-context/routing.md`, "Routing").
4. **A plan has three altitudes, and each is written by one role.**
   Their templates are in `.ai-context/templates/`.
   - The architecture-strategist writes the topic's root `index.md`, and each milestone's
     `plan.md` at that milestone's own boundary, on the owner's permission (loop step 9, "The owner's gates").
   - A fresh `planner` writes one `kickoff.md` per slice, once the slice's predecessors in
     `plan.md` have closed. It hardens that slice against disk into what one `coder` can carry
     out and a `reviewer` can check; the gap analysis is one section of it. Its `## Adjudication`
     is the architecture-strategist's.
   - A `reviewer` writes the review files (loop step 7).
   - **The planner never edits `plan.md`.** A gap goes in the kickoff's "Gaps against `plan.md`",
     and the architecture-strategist amends `plan.md` or rules otherwise.
   - **A verbatim slice has no kickoff and no planner.** Its entry in `plan.md`
     carries its exact text and the owner's approval of it. When a slice qualifies, and what stands in
     for the kickoff, is `.ai-context/plans.md`, "Plans in `tasks/`", "What a plan carries", "The verbatim slice".

   Slices are sized so one `coder` run completes one slice.
5. **The owner approves at the index and milestone altitudes**, or sends the plan back. Inside a
   milestone there is no scheduled stop. The owner's gates and the escalation triggers are stated once,
   under loop step 9.
6. **The architecture-strategist adjudicates the kickoff, then one fresh `coder` executes the
   slice against it.** The coder is deployed only once the kickoff's `## Adjudication` says
   "go". It writes tests alongside the code, and **runs the slice's named mutations before
   committing** — apply the change that should break a test, confirm it does, revert it, report
   the result. If it does not break anything, the protection is not proven and the slice is not
   done (development principle 2). A fix round is part of its slice and runs against the same kickoff.
   A verbatim slice has no kickoff. Its coder is deployed once the slice's go is recorded, is
   briefed from its entry in `plan.md`, and runs no mutations, having none; its fix round runs
   against the same entry (`.ai-context/plans.md`, "The verbatim slice").
7. **Each slice gets a slice review, and each milestone one milestone-close review.** Each is a fresh `reviewer` that audits the artifact without the coder's
   reasoning.
   - **The slice review** audits the diff against the slice's `kickoff.md` as the contract, then
     against the slice's entry and the Constraints in `plan.md`, then against the invariants. It
     re-runs the mutations and looks for ones nobody named — but it should now be **verifying**
     the coder's proof, not supplying it. Three checks follow from the kickoff: a diff touching a
     file not in its Target files is a finding; a measured result delta outside its Expected
     result impact is a finding even when the code is right (for "none", any delta); and its
     stated backward-compatibility posture is checked.
     A verbatim slice's review audits its commit against its entry in `plan.md` instead, for the
     two things `.ai-context/plans.md`, "The verbatim slice" names, and these three checks do not apply to it.
   - **The milestone-close review** runs after the milestone's last slice closes, and again after
     each fix slice (loop step 9). It audits the cumulative diff against `plan.md`'s Acceptance
     criteria and Validation expectations. The diff runs from the sha `plan.md` was authored at to
     the last commit of the slice that closed last, so a re-run's range takes in the fix slice. It
     covers only what no slice review could see: cross-slice interaction and milestone-level
     criteria. It does not re-review slices. It reads, as part of its contract, the
     `## Adjudication` section of each of the milestone's kickoffs and each verbatim slice's
     subsection of `plan.md`'s `## Adjudication`. A ruling there that narrowed scope, deferred work
     or approved a deviation is part of what the criteria mean: a diff that follows it is not a
     finding, and a diff that goes past it is one. It may open the rest of any kickoff where a
     cross-slice finding turns on what that slice was scoped to do. Its brief passes
     `model: opus` (README, "Model assignments").
   - **No reviewer reviews a kickoff.** A kickoff is planning, and the architecture-strategist
     adjudicates it.

   **Every deployment is a fresh agent.** A slice's re-review is a new reviewer briefed from
   the slice's review file, its kickoff, `plan.md` and the new diff; a milestone-close re-run is one
   briefed from the milestone's review files, `plan.md`, the kickoffs' `## Adjudication` sections
   and the extended range. A verbatim slice's
   re-review is briefed from its review file, its entry in `plan.md` and the new diff. No agent is
   ever resumed or messaged. So a brief keeps each command it asks for under that command's
   timeout: a command that times out inside a subagent moves to the background, and the agent is
   woken after the command ends and goes on, with no `SendMessage` call. This was seen twice and
   reproduced. Disabling background tasks with `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS` was
   rejected.
8. **The suite decides.** Green and reviewed, the slice lands. Red, it does not, and the test is
   not the thing that changes.
9. **A slice boundary does not stop the loop; a milestone boundary does.**
   - **At a slice boundary.** A slice closes when the architecture-strategist adjudicates its
     review's APPROVE, or when the owner declines or defers its fix round. The architecture-strategist
     then runs `/checkpoint <topic> slice close`, which makes every write the close owes
     (`.claude/commands/checkpoint.md`, "Occasions"). A slice does not close while a fix
     round is pending: a fix round is part of its slice.
   - **After a slice boundary it goes on without waiting**, and releases the next slice's
     kickoff planner, unless an escalation trigger below has fired.
     For a verbatim slice, what it releases is the coder, once the slice's go is recorded.
   - **At a milestone boundary.** After the last slice closes, the architecture-strategist
     deploys the milestone-close review (loop step 7). Once that review is adjudicated, it reports to
     the owner in one screen, unless the review found something a fix slice within the bound below
     can fix: that fix slice runs first, and the report waits for the review's next run. The report
     lists every trivial resolution recorded in that milestone's kickoffs and in its `plan.md`, and
     every fix slice that ran without asking. The architecture-strategist then **waits**, having run
     `/checkpoint <topic> milestone close` before the report. The milestone's
     close is the owner's scheduled stop. The session that receives the owner's close runs it again,
     or runs `/close-plan <topic> plan close` when that was the last milestone, and that command
     makes the close's writes (`.claude/commands/checkpoint.md`, "Occasions";
     `.claude/commands/close-plan.md`, "Occasions").
   - **When the milestone-close review finds something to fix.** The
     architecture-strategist adds that fix slice to the milestone's `plan.md` under the next free
     number (`.ai-context/templates/plan.md`, "Slices"). Within the bound on added slices below, it
     runs without asking: the owner's approval of `plan.md` is its go, and it runs as an authorised
     fix slice does. Beyond the bound, it is added proposed and reported at the milestone stop
     above, where the owner authorises it or defers it.
     - **Deferred:** each of its items becomes a row in `plan.md`'s Deferred or follow-on work,
       with its trigger, and the milestone's close stays the owner's, with the criteria the review
       failed recorded as failing in its `## Adjudication`.
     - **Authorised:** The owner's authorisation is the fix slice's go, as approving `plan.md` is for
       the slices it lists. The fix slice then runs as any slice does, from its kickoff to its
       close (loop steps 4 to 8 and the slice boundary above), with no scheduled stop inside it. Once
       it closes, the milestone-close review runs again (loop step 7), and this boundary repeats.
   - **An idea taken into a running plan** comes in as an added slice, not a fix slice. The
     architecture-strategist proposes it in the milestone's `plan.md`, under the next free number,
     and the owner authorises it; it is then recorded there and runs as any slice does. Triage never
     routes an idea there. The route, and its added-milestone form, is defined once, in `.ai-context/routing.md`,
     "Small work".
   - **The bound on added slices.** Each milestone's `plan.md` states N, its number of planned
     slices, and the owner sees N when approving it. N changes only by an amendment to `plan.md`
     that the owner approves. Beyond N the milestone may add up to two slices, fix slices and idea
     slices together. A fix slice within those two runs without asking, and the milestone-close
     report lists it. An idea slice within them still needs the owner's authorisation, because it
     changes scope. A third added slice, and each after it, of either kind, is a stop: the
     architecture-strategist reports it to the owner with the count and why, at the milestone stop
     above for a fix slice and when it proposes an idea slice, and waits. Fix rounds are not
     counted; development principle 1 governs them. Nearing the bound never changes a slice's
     scope, a review's verdict or whether a fix round runs: work that needs more slices stops and
     goes to the owner.
   - **A plan in the older `stepNN` layout** stops at every step boundary, because its Step is a
     milestone (`.ai-context/templates/terminology.md`).

   **The owner's gates:**
   - **The owner's scheduled stops:**
     - approving the root index;
     - per milestone: permission to formulate its `plan.md`; approval of that `plan.md`; and its
       close, after the milestone-close review.
   - **Asking permission for a milestone's `plan.md` names its protected files.** The architecture-strategist names each file on the
     protected surface (README, "The protected surface") that the milestone is expected to change, or says
     it expects none. For each one it names, it asks the owner whether the change goes by a verbatim
     slice (`.ai-context/plans.md`, "Plans in `tasks/`", "The verbatim slice"). The milestone's `plan.md` records the owner's
     answer in "Decided in this plan" and says at its top which of its files are protected. A
     protected file found only while drafting is put to the owner at the plan's approval instead. This
     rule stands in place of a protected-file flag in the plan template, which was declined.
   - **Inside a milestone there is no scheduled stop.** The owner's approval of `plan.md` is the go
     for every planner, coder and reviewer that milestone deploys. The session that receives that
     approval sets `plan.md`'s Status line to `approved <date>` and the milestone's Milestone index
     cell to `in flight <date>`, and appends `close mNNplan` (`.ai-context/routing.md`, "The ownership table").
     The architecture-strategist releases each slice's kickoff planner, adjudicates the kickoff
     (`## Adjudication`), releases its coder, and adjudicates its review.
     For a verbatim slice it checks the entry against `.ai-context/plans.md`, "The verbatim slice" and records the go, in
     place of releasing a planner and adjudicating a kickoff.
   - **Escalation triggers.** Each is an unscheduled stop. The architecture-strategist
     runs `/checkpoint <topic> escalation`, reports to the owner, and waits. Where the agent that raised the item wrote an explanation under it
     (`.ai-context/templates/elaboration.md`), the report stays one screen and names that file and
     item rather than restating it. The session that
     receives the owner's ruling writes it into the `## Adjudication` where the item was
     escalated, then runs `/checkpoint <topic> escalation` again, every time, and the loop goes on
     (`.claude/commands/checkpoint.md`, "Occasions").
     1. **A change of direction.** A slice surfaces something that would fundamentally change the
        milestone's direction, or the topic's. That is any change to a milestone's Objective, to
        its done-when, or to the root index's Goal, Desired end-state or milestone list.
     2. **A critical assumption in analysis work.** An impact-analyst, a research-reviewer, or a
        kickoff's gap analysis cannot proceed without assuming something it has not measured,
        and the slice's result depends on it. The assumption goes to the owner before anything is
        built on it.
     3. **Anything unexpected that is more than trivial.** Trivial means **all** of these hold:
        the architecture-strategist can resolve it inside the approved `plan.md`; no slice's
        Objective, Target files or done-when changes; nothing is assumed that has not been
        measured; and the owner would not plausibly have ruled differently. Anything else goes to
        the owner. Some examples: a suite count that does not match its arithmetic; a Target file the
        plan did not name; a review MUST that the kickoff cannot absorb; a third review round on
        one slice; a protected-surface file appearing in a diff.
        **For a verbatim slice, a finding against the entry's approved text, and a coder's report
        that it cannot apply that text exactly, are never trivial, whatever the four conditions
        above say** (`.ai-context/plans.md`, "The verbatim slice"): the owner approved the text, so only the owner changes it.
     4. **A decision the owner keeps.** Where no topic is open, it goes to the owner in the
        session's report, with no `/checkpoint`. A decision is the owner's when any one of these
        holds:
        - it **changes live risk** (`CLAUDE.md`, "Project parameters"), as a diff to approve;
        - it **costs money, creates an account, or needs the owner's credentials or an
          administrator prompt;**
        - it is **hard to reverse or outward-facing;**
        - **two principles genuinely conflict;**
        - it **changes how the system fundamentally operates** (`CLAUDE.md`, "Project parameters", "Fundamental changes").
     - **When in doubt, it goes to the owner.** A failed deployment or a denied permission is already
       a stop under the architecture-strategist's definition. It is not re-stated as a trigger.
   - **What a trivial resolution still owes.** The architecture-strategist records it in the
     slice's `## Adjudication`, or, for one made while adjudicating the milestone-close review, in
     the `## Adjudication` of the milestone's `plan.md`, which records each of that review's
     findings with its ruling, trivial or not. It lists each trivial resolution in the
     milestone-close report. The owner sees every such resolution at the milestone stop, so none is
     invisible. An amendment to `plan.md` that is not trivial is trigger 1 or 3.
     A verbatim slice has no kickoff, so its trivial resolutions are recorded in its subsection of
     `plan.md`'s `## Adjudication`, which the milestone-close report already lists from.

   The go is bounded by the slices an approved `plan.md` lists, and by the fix slices the bound on
   added slices lets run without asking. An earlier rule ran the loop until
   the plan was done, and sessions then ran until a rate limit rather than to a reportable point.
   Every slice boundary still runs `/checkpoint`, so a session that ends at a limit ends at a
   recorded point.

## How much of a plan to read

**The architecture-strategist reads the root index, the open milestone and the open slice, and
nothing closed, except what the milestone boundary below names.** Not a closed milestone's `plan.md`, and not a closed slice's
folder.
- **Between milestones** (the last one closed, or the next one's `plan.md` drafted and not yet
  approved): the index, and that drafted `plan.md` if there is one.
- **Inside a milestone:** the index, the open milestone's `plan.md`, and the open slice's
  `kickoff.md` and review files.
  For a verbatim slice, its entry and its subsection of `## Adjudication`, both in `plan.md`,
  stand in for the kickoff.
- **While a milestone closes** (from the last slice's close until the owner closes the milestone): the
  index, the milestone's `plan.md`, its milestone-close review files, and the `## Adjudication`
  section of each of the milestone's kickoffs, for the list of trivial resolutions. Nothing else
  from a closed slice.

A brief names **one** slice: its `kickoff.md`, and the sections of `plan.md` the kickoff cites.
A verbatim slice's brief names its entry in `plan.md` instead.
**If a brief needs a second slice's kickoff, the slice is wrongly scoped** — that is a finding
about the plan, not a reason to read more. The milestone-close review reads across slices by
design (loop step 7).

When this rule was added, an index plus one open step was 50,564 bytes against 213,494 for the
whole plan, a 76% cut on every brief.

The same rule governs reading a plan you are *amending*. A divergence is written where it belongs
(`.ai-context/development-principles.md`, "A third class: divergence"): into the open slice's
`## Adjudication`, or into `plan.md`. That needs the index, the milestone's `plan.md` and at most
the open slice's kickoff — never the whole plan.
