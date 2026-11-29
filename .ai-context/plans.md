# Plans

**What this is about.** A plan's folder under `tasks/`, its review files, and what a plan carries.

**Why it matters.** The planner, coder and reviewer write into these folders, to these rules.

**What is being done.** The layout, then the three documents of a plan and the verbatim slice.

**Expected outcome.** Each agent knows where its files go and what its document must hold.

## Plans in `tasks/`

A plan laid out with `stepNN/` folders keeps that layout and is not rewritten: its Step is a
milestone (`.ai-context/templates/terminology.md`).

**Layout.** One folder per plan, `tasks/<kebab-topic>/`, where the topic matches
`[a-z0-9]+(-[a-z0-9]+)*`, the pattern `/resume-plan` enforces. The names `archive`, `notes`,
`probes` and `scratch` are kept for scratch folders and are never chosen as a topic; no command
checks this. Each topic folder holds:
- `index.md` — the root index: milestone index, cross-milestone decisions, deferred work, and the
  Resume section
- `_ai_session_id.log` — the session log (`.ai-context/routing.md`, "The session log")
- `assess/` — the feasibility window's artifacts: `recommendation.md` (the 2c recommendation, written
  for inline and analyst assessments alike), `impact_report.md` when the analyst ran, and its notes
- `mNN/`, zero-padded (`m01/`) — one milestone: its `plan.md`, whose `## Adjudication` records the
  milestone-close review's rulings, its milestone-close review files, and every artifact an agent
  produces for the milestone rather than for one slice
- `mNN/sNN/` (`m01/s02/`) — one slice: its `kickoff.md`, its review files, and **every artifact an
  agent produces for it**: mutation exports, notes, a commit-message draft
  (a verbatim slice's folder holds no `kickoff.md`: `.ai-context/plans.md`, "What a plan carries", "The verbatim slice")
- `cost-summary.md` — written by `summary` when a plan ends (`.claude/commands/close-plan.md`,
  "Occasions"), replaced if re-run

**Review files** are written by the reviewer, into the folder of what it reviews: `review.md` for
the first review, then `review_r<n+1>.md` for the re-review after fix round *n* (`review_r2.md`
after the first). A slice's are in its `sNN/`, a milestone-close review's in its `mNN/`, where the
re-run after the milestone's *n*th fix slice is `review_r<n+1>.md` (loop step 9). **No file
records a coder's return:** the architecture-strategist records it in the kickoff's
`## Adjudication`, with the commit, or that there is none, and the suite count the coder reports.
So every phase of a slice can be read from its folder (the phases are in
`.ai-context/templates/plan.md`, "Slices").
A verbatim slice has no kickoff: its coder's return is recorded in its subsection of `plan.md`'s
`## Adjudication`, and its phases are read from there and from its folder.

**Nothing under `tasks/` is tracked**, and the folders are purged periodically.
So a plan exists only on the host that holds it, and resuming a plan by name works only there. SESSION.md,
which is tracked, names the host for that reason.

**What a plan carries.** Defined here and in the templates it names, and nowhere else.

*Three documents, three templates.* A plan is a root `index.md`, one
`mNN/plan.md` per milestone and one `mNN/sNN/kickoff.md` per slice, each written from its template
in `.ai-context/templates/` by the role loop step 4 names. The template is the list of sections
and what each carries. This passage states only the rules every plan keeps, and a template that
disagrees with it is a finding against the template.

**How they are written.** Every document an agent writes
opens with a plain summary and states how each problem it raises arises, what it costs and
whether it changes the design, as `.ai-context/templates/writing.md` describes. That file also
names the two files with a fixed schema that need no summary. A section citation names its file,
then the section's name in full and in double quotes, as in `.ai-context/templates/writing.md`,
"The summary"; `README` stands for `.ai-context/README.md`, and a loop step written just before the name for `.ai-context/loop.md`, and
`tests/test_doc_references.py` reads no other form.

**Who writes it.** The architecture-strategist writes the root index and each `plan.md`. A
fresh `planner` writes every kickoff, a documents-only slice included: command and agent files
count as documents, and most review findings were gaps between a plan and text already on disk.
The documents-only exemption is removed. The verbatim slice,
below, is not that exemption returning: it has no kickoff for anyone to write, and the
architecture-strategist writes no text the owner has not approved.
- **`/formulate-plan` writes the root index only**, in session. It deploys no planner and no
  coder. It stops when the index is written, and the owner approves it (`close plan`) or sends it back.
- **A milestone's `plan.md`** is written by the architecture-strategist in session, at that
  milestone's boundary and on the owner's permission (loop step 9, "The owner's gates"). The topic is already
  planned, so no command writes it, and after a clear `/resume-plan <topic>` is the way back in.
  The owner approves it (`close mNNplan`) or sends it back.

**The verbatim slice.** A slice skips the planner when
all three of these hold, and each is checked on the page, never judged:
1. Its entry in the milestone's `plan.md` gives every change as exact text, and says where it goes:
   the file, and the existing text it follows or replaces (the template's **Exact text** field).
2. The owner approved that text, and the entry quotes that approval with its date (the **Approval**
   field).
3. It changes documents only, never code, tests, scripts or config, and no file that loop step 2b
   counts as a code file. Code needs its tests designed, and designing them is what a kickoff
   is for.

If any one fails, the slice is a normal one, with a planner and a kickoff.
- **The route.** Such a slice has no `kickoff.md`. The architecture-strategist checks the three
  conditions against the entry, records the go, and deploys one fresh `coder`, briefed from the
  entry. The coder applies the text exactly, runs the suite and commits once. The exact text is the
  words and formatting inside the quote, without its `> ` markers. The coder may re-wrap lines but
  not reword them. If it cannot apply the text exactly, because the anchor is missing or appears
  more than once, or the text conflicts with what is there, it stops and reports, and does not
  adapt the text. A fresh `reviewer` then audits that commit for
  two things: that the diff is the entry's text and nothing else, and that the text is right where
  it lands (it reads cold and contradicts nothing near it).
- **Who rules what.** A diff that departs from the entry's text is fixed by a fix round that
  restores the text, and that fix may be trivial under loop step 9's trigger 3. A finding against
  the text itself, and a coder's report that it cannot apply the text, go to the owner, because the owner
  approved that text. Neither is ever trivial, whatever trigger 3's four conditions say. Amending
  the entry's text is the owner's.
- **Where its records go.** Wherever a file of the contract (`.ai-context/README.md`, "The contract's files") names a
  slice's `## Adjudication` (the go, the
  coder's return, each review's ruling, a trivial resolution), a verbatim slice's is its own
  subsection of the milestone `plan.md`'s `## Adjudication`, headed with the slice. The milestone
  stop already lists the trivial resolutions recorded in `plan.md`. Its review files go in its
  `sNN/` folder, as any slice's do.
- **What it does not carry.** It changes no code or test, so it adds no protection and has no
  mutation set; the suite still decides (loop step 8). The protected-surface rule applies
  unchanged: a change to a protected file needs the owner's explicit approval of that change, as it
  would in any slice. The entry's quoted approval is that approval, because the owner approved the exact
  text and where it goes. When the file is protected surface, the text put to
  the owner and the record of the go both say so, so that the owner approves knowing it.
- **Why it is not the removed exemption.** That exemption let the architecture-strategist write a
  documents-only plan itself. Here it writes no text the owner has not approved, a coder applies the
  text, and a reviewer who wrote neither audits it, so whoever proposes the text still does not
  certify it. The reason the exemption was removed, gaps between a plan and the text already on
  disk, is met by the coder's stop on a missing, duplicate or conflicting anchor and by the
  reviewer's in-place read. For a change this small, the kickoff mostly repeats the plan back,
  and it is the costliest of the three steps. Rejected: the architecture-strategist making such
  edits itself on the owner's approval each time, which would audit its own wording and rest each
  grant on its judgement that the change was small enough, the case-by-case opening that was refused;
  and the architecture-strategist writing the kickoff itself, which puts it in the
  planner's role.
- **Each loop step keeps its own caveat.** Every loop step that a verbatim slice changes keeps its
  own sentence pointing here, and these are not folded into one pointer, because the caveat is
  wanted where each step is read. The one trigger for a fold is a verbatim slice mis-run at a step
  whose caveat the fold would remove.

**Every plan keeps these:**
- **Counts are arithmetic from a named measurement.** A count in the root index or a `plan.md` is
  arithmetic from the last MEASURED baseline, with the sha and who measured it; a kickoff's
  baseline is measured by its planner, or marked unmeasured. The architecture-strategist measures
  the suite only with the suite runner on its approved-tools list, at `/checkpoint`
  (`.claude/commands/checkpoint.md`, step 6); any other count it states is carried from a named
  measurement, and a count stated as though measured has already cost one adjudicated divergence
  (the 731 baseline that was really 735).
- **A slice that adds or depends on a protection carries the full MUTATION SET** in its kickoff. A
  predicate containing `and` or `or` is at least two clauses: one mutation per clause, each naming
  which assertion should fail and on what value. One mutation for a multi-clause predicate is how
  nine consecutive steps shipped with a clause nobody had mutated. If the clauses cannot be
  enumerated, say so: that is a finding about the design, never a reason to write "None". "None",
  with the reason, is valid only for a slice that neither adds nor depends on a protection.
- **Every kickoff names the protected surface** wherever the slice goes near it, even to say it
  does not.
