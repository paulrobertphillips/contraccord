# `contraccord`

A development system for one person who has AI coding agents write the code of a long-lived
project: written rules, agent definitions, commands, hooks and tests, kept in the project's own
repository.

**Status.** A proof of concept. `contraccord` has so far been used with trade analysis projects,
on Windows only.

**The technical report.** [`docs/contraccord.html`](docs/contraccord.html) describes the design
in full: the problem it addresses, who is involved, how work flows, what enforces each rule, and
where the design is weak. GitHub shows an `.html` file as source code, so to read the report,
download the file and open it in a browser. Install also copies it into each project it is
installed in.

**Contents:**  
[1. What it is](#1-what-it-is)  
[2. What it is not](#2-what-it-is-not)  
[3. How it works](#3-how-it-works)  
[4. Getting started](#4-getting-started)  
[5. Method and evidence](#5-method-and-evidence)  
[6. Repository structure](#6-repository-structure)  
[7. Commands](#7-commands)  
[8. Agents](#8-agents)  
[9. Tools and settings](#9-tools-and-settings)  
[10. Adopting it](#10-adopting-it)  
[11. Licence](#11-licence)  

---

## 1. What it is

Coding agents can write a project's code faster than one person can read it. Once the
project's owner stops reading every change, there has to be another way to know the work is
right and to keep the owner in charge of it. Four problems stand in the way:

* **An agent's word.** The agent that wrote a change reports it correct. Its report is a claim,
  and code that looks right can be wrong in ways its author does not see.
* **Tests that cannot fail.** A test that cannot fail makes a broken protection look proven, and
  the suite stays green.
* **The agent doing the work itself.** If the agent the owner talks to writes the
  code, nobody independent checks it, and decisions the owner meant to keep are made along the
  way.
* **Context cost.** Long-running work builds up context. An agent resumed for another round
  carries its whole earlier context into every call, and a plan read whole is paid for on every
  read.

`contraccord` answers each:

* **Nothing is accepted on an agent's word.** Every change is checked by the test suite and by a
  second agent that did not write it, against a plan the owner approved.
* **Every protection is shown able to fail** before it is relied on: a test that guards a rule
  must catch a deliberate break of that rule.
* **The agent the owner talks to plans and checks, and decides nothing.** It is barred from
  editing code; the owner sets direction and approves at fixed points.
* **Fresh agents and layered plans.** No agent is resumed: each one is new and briefed from files
  on disk. Plans are split into levels, so each agent reads only the level it needs.

**Human oversight** is kept without reading every diff. Every plan's folder has the same layout,
so the owner can see how far any piece of work has got; every report to the owner follows one
writing standard; and work stops for the owner at fixed points and when a named trigger fires.

It is not a program to run. It is installed into a project's repository, beside its code, as
written rules, agent definitions, commands, and the hooks, permission rules and tests that hold
some of those rules mechanically. Claude Code loads them. The report sets out each problem with
the rule that answers it.

**The name.** `contraccord` is a coined word drawing on *contra*, challenge and independent
scrutiny, and *accord*, agreement and cooperation. It began with *Nullius in verba*, the Royal
Society's motto, roughly "on the word of no one". The design follows the same line: agents
cooperate on shared work, and independent checks decide whether that work is accepted.

---

## 2. What it is not

* **Not measured against another way of working.** It claims no gain in speed, cost or the time
  the owner spends reviewing.
* **Not for a team.** It is built for one owner, not for a team or an organisation.
* **Not a proof that the owner approved something.** The agent that receives the owner's
  approval writes the record of it, and nothing checks that record against what the owner said.
* **Not as broad as others in the field.** It has no review by another vendor's model, no
  parallel worktrees, no support for other agent hosts, no dashboards or telemetry of agent runs,
  and no scenario tests for its rules. The landscape survey (section 5) found each of these
  elsewhere.

The report's section on where the design is weak lists the rest, each with how it arises and
what it costs.

---

## 3. How it works

**The owner** is the one person the system works for. The owner sets direction, approves plans
and rules on questions. The agents propose; the owner decides.

**The main session is the architecture-strategist.** The session the owner talks to turns the
owner's direction into plans, deploys the other agents and settles their disagreements. A hook
refuses its file edits to anything but the rules documents and the documents the project lists.

**Work is planned at three levels.** A *plan* covers one topic, and its *root index* divides it
into *milestones*. Each milestone's plan divides it into *slices*, each sized for one run of a
coding agent. Before a slice is coded, a planner writes a *kickoff* for it, listing the files the
slice will change, the checks to run, and the result each check should produce. The planner waits
until the earlier slices have closed, so the kickoff works from the files as they currently are.
Plans live in `tasks/<topic>/`, a folder git ignores.

**The owner approves at fixed points:** the root index; for each milestone, permission to write
its plan, the plan itself, and its close after a final review. Approving a milestone's plan is
the go for every slice in it. Between those points the work stops for the owner on an
*escalation*, when one of four named triggers fires: a change of direction, an assumption nobody
has measured, anything unexpected that is more than trivial, or a decision the owner keeps, such
as one that costs money or faces the public. It also stops when a deployment fails or a permission
is denied, and when a third slice is added beyond those the milestone's plan named. A surprise is *trivial* only when
four written conditions hold; the main session then resolves it, records it, and lists it for the
owner at the milestone's close. When in doubt, it goes to the owner.

**Each slice runs the same way, with a fresh agent at each step:**

```mermaid
flowchart TD
    A["the milestone's plan, approved by the owner"]
    B["a planner writes the slice's kickoff"]
    C["the main session checks it and gives the go"]
    D["a coder writes the code and its tests, runs the checks, commits once"]
    E["a reviewer audits the commit against the kickoff"]
    F["the next slice"]
    A --> B --> C --> D --> E --> F
```

No agent is resumed or messaged after it reports. Each is briefed from the files on disk, and the
settings deny the one tool that would continue a finished agent. One path stays open: a command
that times out inside an agent moves to the background, and the agent is woken when it ends, so
each brief keeps its commands under their timeout. The suite decides: a failing suite blocks a
change, and a test is never weakened to let a change pass.

**A protection must be shown able to fail.** For each test that guards a rule, a slice that adds
or relies on it names one deliberate break, a *mutation*, per clause of the rule. The coder runs
each before committing and reports which assertion failed and on what value, and the reviewer
runs them again.

**Some files change only with the owner's approval:** the agent definitions, the list of
commands the main session may run, the project settings file, every test whose docstring states
an invariant, and the files the project adds to the list. For these the owner can approve the
text itself: a coder applies it word for word, and a reviewer checks that the commit is that text.

**Where the work stands is written down** in [`SESSION.md`](.ai-context/SESSION.md), in one
screen, which a hook prints at the start of every session.

The full loop is in [`.ai-context/loop.md`](.ai-context/loop.md). The report walks through it,
with the reason for each rule.

---

## 4. Getting started

Requirements:

* Claude Code, which loads the agents, commands, hooks and permission rules from `.claude/`.
* Python 3 with pytest. The tests and the tools use only pytest and the standard library. Used with
  Python 3.14.
* git. Install and uninstall call it to check that the project is a clean work tree. The suite lists the files it scans with git, so it runs only in a git work tree.
* Windows. The tests and the install, update and uninstall commands have been run on Windows
  only; macOS and Linux are untested. The hooks run the interpreter named in
  `.ai-context/project.json`, which ships with a Windows path. [Adopting it](#10-adopting-it)
  says how to name another before installing.

In brief: commit the project so that its work tree is clean, run install from a checkout of this
repository, run the suite and commit, then open the project in Claude Code and run `/start-up`.
For a first look at the system, run `/quick-start` first and ask it anything.
[Adopting it](#10-adopting-it) gives each step in full, with update and removal.

---

## 5. Method and evidence

Before this README was written, three surveys compared the system with what already exists, so
that its public description would not claim as new something other projects already do. The
system's `research-reviewer` agent ran them on 2 November 2026, while publishing the system as a
template was being assessed:

* **The landscape survey** asked what exists near it: about 45 agent workflow collections,
  agentic development frameworks and published methods, 18 of them read from their own README.
* **The human-in-the-loop survey** asked where other tools ask a person to approve, and what
  the research says about whether approvals work: 15 tools and methods, one agent framework and
  two vendor guides, read mostly at documentation level.
* **The context survey** asked how other tools decide when to compact or clear a session: the
  agent host's own documentation, 9 templates, plugins or hook kits, 10 other agentic tools, 2
  engineering posts and 11 papers or reports.

In the landscape and context surveys each finding was marked verified, if it was seen directly that
day in a response, a file or a command's output, or read, if it came from documentation or a search
summary. The human-in-the-loop survey ran nothing outside the repository, so every finding in it is
read. "Not found" mostly rests on reading other projects' documentation, not running them, and one
of the closest matches was six weeks old with no stars, so more like it probably exist. The surveys
describe the system as it stood on that date, in the project where it was developed.

The surveys are not published. They are agents' reports, and by the system's own starting point an
agent's report is a claim, not evidence, so each row names the files where a reader can check the
trait directly. On 3 December 2026 a second agent checked each claim in this section against the
passage it rests on. It did not re-run any survey, so it checked that each claim matches its
source, not the surveys' own findings.

Each row below is a trait not found among those surveyed. Why it matters names the problem from
[section 1](#1-what-it-is) the trait answers, and what goes wrong without it.
The Survey column names the survey, or the surveys, that did not find it.

| What it does | Why it matters | Survey | Where it is |
|:--|:--|:--|:--|
| Every protection a change adds is shown able to fail. Each clause gets its own mutation, run before commit, reported with the assertion that failed and on what value, and run again by the reviewer. | *Tests that cannot fail.* A test that cannot fail looks the same as one that works until the day it is needed. This finds it before the commit. | The landscape survey | `.ai-context/README.md`, `.ai-context/plans.md`, `.ai-context/templates/kickoff.md` |
| Tests guard the system's own rules. They fail if the deny rules, the approved-tools list, the session settings or the edit guard drift from what the rules say. The survey read other projects' READMEs, not their test folders, so this rests on their READMEs not describing such tests. | *Tests that cannot fail.* A hook or permission rule can be edited away while the suite stays green. Here the suite goes red instead. | The landscape survey | `tests/test_git_deny_rules.py`, `tests/test_approved_tools.py`, `tests/test_settings_guard.py`, `tests/test_strategist_edit_guard.py` |
| No agent is ever resumed. The harness denies the one tool that continues a finished agent, and a test keeps that rule in place. A command that times out inside an agent can still wake it, so briefs keep commands under their timeout. | *Context cost.* A resumed agent carries its whole earlier context into every call, so each round costs more than the last. A fresh agent briefed from disk starts small. | The landscape survey; the context survey | `.claude/settings.json`, `tests/test_subagent_freshness.py`, `.ai-context/loop.md` |
| The session that orchestrates is defined as deciding nothing: it plans and adjudicates, and the owner decides. A hook also refuses its file edits to anything but its listed documents. The landscape survey found an orchestrator barred from editing in a few projects; the human-in-the-loop survey found none that both strips the orchestrator of decisions and enforces its no-code boundary in the harness. Measured on Windows only. | *The agent doing the work itself.* The agent the owner talks to is not the one that writes the code, or makes the owner's decisions. | The human-in-the-loop survey; the landscape survey | `.ai-context/README.md`, `.claude/agents/architecture-strategist.md`, `.ai-context/tools/strategist-edit-guard/strategist_edit_guard.py` |
| Protected files can be approved word for word. The owner approves the exact text, a coder applies it exactly, and a reviewer checks that the diff is that text. | *An agent's word.* What lands in the files that hold the rules is the text the owner approved, not an agent's rewording of it. | The human-in-the-loop survey; the landscape survey | `.ai-context/plans.md` |
| "Trivial" has a written test of four conditions, and every trivial ruling is listed for the owner at the next scheduled stop. | *Human oversight.* A small decision made on the owner's behalf is not lost; the owner sees each one at the next stop. | The human-in-the-loop survey | `.ai-context/loop.md` |
| Plans have three levels, a root index, a milestone plan and a slice kickoff, each written by one role. | *Context cost; human oversight.* Each agent reads only the level of plan it needs, not the whole plan. Every topic's folder has the same layout, so the owner can see at any time how far the work has got. | The landscape survey | `.ai-context/loop.md`, `.ai-context/templates/index.md`, `.ai-context/templates/plan.md`, `.ai-context/templates/kickoff.md` |
| Rejected ideas are kept with their reason, in a log with classes and revisit triggers, so they are not proposed again. | *Human oversight.* A ruling the owner made holds. A later session that does not know why an idea was turned down finds the reason in the log, so the owner does not rule on it twice. | The landscape survey | `.ai-context/ideas/rules.md` |
| Every report follows one writing standard: each problem says how it arises, what it costs, and whether it changes the design. | *Human oversight.* The owner rules on reports, not on every diff, so each report has to carry what a ruling needs. | The landscape survey | `.ai-context/templates/writing.md` |
| A reset is reconciled, not trusted. On resume, every agent the record names is marked found or lost, and work it had not reported is treated as unverified. Whether it is safe to clear depends on whether an agent is still running. | *An agent's word.* Work an agent was doing when the session reset is not taken as finished or correct until it is checked. | The context survey | `.claude/commands/resume-plan.md`, `.claude/commands/checkpoint.md` |

---

**Sections 6 to 10 are reference:** the files the system adds to a project, the full command,
agent and tool tables, and how to install, update and remove it.

## 6. Repository structure

```
contraccord/
  .ai-context/
    README.md                  entry to the rules: roles, protected files, proving a protection
    loop.md                    the development loop and your approval points
    plans.md                   what a plan holds and where its files go
    routing.md                 how a topic moves from idea to plan, and its records
    session-record.md          the schema of the session record
    development-principles.md  three principles, and when a decision goes to you
    principles/                your project's principles and decision log (seeds)
    SESSION.md                 where the work stands (seed)
    open-work.md               work waiting on you or on a trigger (seed)
    project.json               your project's settings (seed)
    manifest.json              the files install copies, with their checksums and the version
    ideas/                     the ideas log (seed) and its rules
    templates/                 templates for plan documents, and the writing standards
    tools/                     the scripts, and the list the main session may run (seed)
      template/                install, update and uninstall, and three seeds' empty forms (not installed)
  .claude/
    agents/                    six agent definitions
    commands/                  nine commands
    settings.json              hooks, permissions and environment (merged)
  docs/                        the technical report on the design
  tests/                       the tests that guard the rules; test_template_*.py are not installed
  .gitignore                   (merged)
  CLAUDE.md                    your project's values (seed)
  LICENSE                      (not installed)
  README.md                    this page (not installed)
  pytest.ini                   (seed)
```

A *seed* ships with placeholders for your project to fill, and install copies it only where your
project has none. A *merged* file is merged into your own. A file marked *not installed* belongs
to this repository only. Every other file is *managed*: install copies it and update replaces
it. [Adopting it](#10-adopting-it) says how each is treated.

---

## 7. Commands

Each command is a file in [`.claude/commands/`](.claude/commands/). A `<topic>` is the name of a
plan's folder, `tasks/<topic>/`: lowercase letters and digits, in words joined by hyphens. Every
command that takes a topic refuses any other form.

| Command | Arguments | What it does |
|:--|:--|:--|
| [`/start-up`](.claude/commands/start-up.md) | None; any argument is refused. | Sets up a project the template was just installed in, once: runs the inventory, reads only the files it flags, asks you what is still open, writes its proposal, and shows you the proposal and the settings writer's check of it. It then walks you through running the write yourself, because the write's flag is your approval and a session that could pass it could approve its own change, and runs the suite. Writes only the proposal. |
| [`/quick-start`](.claude/commands/quick-start.md) | Your first question, optional. | Answers a new user's questions about the system from the page and the rules' README: what it is, where you approve, the commands, and what to do next. Writes nothing. |
| [`/assess-ideas`](.claude/commands/assess-ideas.md) | The ideas, as free text. Empty: it says it is ready and waits. | Triages each idea by the rubric in the ideas rules, sizes it by counting the code files it would touch (four or more sends an impact-analyst), recommends a plan, a bundle or a record, and stops for your decision. When a review of the ideas held as `record` is owed, it runs that first. |
| [`/decide-direction`](.claude/commands/decide-direction.md) | `<topic>`, required. | For a topic whose assessment is finished and undecided: shows its recommendation, takes your decision, records it as the routing rules define, and names the next command (`/formulate-plan <topic>` for a plan). Your decision is one of three classes. **`plan`**: the idea becomes a topic of its own, and `/formulate-plan <topic>` writes its plan next. **`bundle:<theme>`**: it waits to be done together with other open ideas on the same theme, and becomes a plan only by being assessed again. **`record`**: it is logged in the ideas log with a trigger for when to revisit it, and nothing is built. You can also decline to take it forward (rejected, research or deferred). |
| [`/formulate-plan`](.claude/commands/formulate-plan.md) | `<topic>`, required, then optional text: your direction, for a topic opened without an assessment, or otherwise your note for the plan. | Writes the topic's root index and nothing else, then stops for your approval or send-back. With no folder for the topic and a direction given, it asks you first, then opens the topic. |
| [`/resume-plan`](.claude/commands/resume-plan.md) | `<topic>`, optional. Empty: the one active plan; with two or more, it asks which. | After a clear or a compaction: compares the session record with `git log` and the list of agents, marks each recorded agent found or lost, reads only what the plan's position needs, reports in one screen and waits for your go. Deploys no agent. |
| [`/checkpoint`](.claude/commands/checkpoint.md) | `<topic>` then `<occasion>`, both optional. The occasion is one of `slice close`, `milestone close`, `escalation`, `failed deployment`, `agent deployed` or `on demand`, the default. Empty: the topic this session worked on, `on demand`. | Writes the session record for one plan at one occasion, records the suite count, commits the record, and ends by saying whether it is safe to clear the session. You run it as `on demand`; the main session runs the other occasions where the loop names them. |
| [`/close-plan`](.claude/commands/close-plan.md) | `<topic>` then `<occasion>`, both required. The occasion is `plan close`, `plan drop` or `plan abandon`. | Ends a topic in the session that received your ruling: the normal close after its last milestone, a drop at a milestone stop, or an abandonment before it is planned. Writes the record, runs the cost summary at a close or a drop, commits and reports. Refuses while an agent this session deployed on the topic is still running. |
| [`/elaborate`](.claude/commands/elaborate.md) | An item, optional: a file and an item in it, an item id shown in the conversation, or quoted text. Empty: the item in the last report. | Explains one item put to you, such as an escalation or a review finding, for a reader who has not followed the work: the terms it rests on, the reason for the rule and what each option changes. Writes nothing and rules on nothing. |

---

## 8. Agents

Each agent is a file in [`.claude/agents/`](.claude/agents/). The model and the effort are the ones
its definition names.

| Agent | Model | What it does |
|:--|:--|:--|
| [`architecture-strategist`](.claude/agents/architecture-strategist.md) | `opus`, effort medium | The main session. Writes the root index and each milestone's plan, deploys the other agents, settles their disagreements and keeps the session record. Decides nothing, edits no code, tests or scripts, and runs only the approved commands. |
| [`planner`](.claude/agents/planner.md) | `opus`, effort medium | Writes one slice's kickoff: the files, the gaps between the plan and the code on disk, the checks and the mutations. Writes no code. |
| [`coder`](.claude/agents/coder.md) | `sonnet`, effort medium | Carries out one slice against its kickoff, writing the code and its tests together, and runs the named mutations before it commits. |
| [`reviewer`](.claude/agents/reviewer.md) | `sonnet`, effort medium | Audits one slice's commit against its kickoff, or a milestone's whole diff against its plan, and against the invariants. Gets the work, not the coder's reasoning. |
| [`research-reviewer`](.claude/agents/research-reviewer.md) | `opus`, effort medium | Surveys outside sources when a decision needs evidence from beyond the repository. Returns cited findings, never a recommendation to act. |
| [`impact-analyst`](.claude/agents/impact-analyst.md) | `sonnet`, effort medium | Measures what an idea would touch before any plan is written: files, invariants, protected files, tests and size. Never recommends going ahead. |

A milestone's final review runs on `opus` by an override in its brief.

---

## 9. Tools and settings

The scripts are in [`.ai-context/tools/`](.ai-context/tools/).

| Tool | How it runs | What it does |
|:--|:--|:--|
| [Suite runner](.ai-context/tools/run-suite/run_suite.py) | No arguments; it refuses any, with exit code 64. | Runs the whole suite exactly as a plain `python -m pytest` does, so the count it prints is always the whole suite's. |
| [Cost summary](.ai-context/tools/cost-summary/cost_summary.py) | `summary tasks/<topic>`, or `tally --projects-root <dir> [--rates <file>] <session-id>...` | `summary` estimates the token cost of each step of a plan from the session transcripts on this machine, priced from [`rates.json`](.ai-context/tools/cost-summary/rates.json), and writes `tasks/<topic>/cost-summary.md`. `tally` prints the token totals of the sessions named, as JSON. An estimate at list price, not a bill. |
| [Edit guard](.ai-context/tools/strategist-edit-guard/strategist_edit_guard.py) | By a hook, before every Edit, Write or NotebookEdit. | Refuses the main session's edits inside the repository to anything but the documents the guard lists and the files and folders `strategist_documents` names in the project settings. Other agents are not affected. |
| [Session-start printer](.ai-context/tools/session-start/session_start.py) | By a hook, at session start. | Prints the session's id and the host's name, which the main session writes into a plan's session log. |
| [Project settings reader](.ai-context/tools/project-settings/project_settings.py) | Not run on its own; the guard and the tests load it. | Reads [`.ai-context/project.json`](.ai-context/project.json) and refuses a broken file with a message naming what is wrong. |
| [Inventory](.ai-context/tools/start-up/inventory.py) | No arguments; it refuses any, with exit code 2. | Prints a JSON inventory of the project it is installed in, as start-up's first step: the top-level folders with their file counts and extensions, the Python packages, the virtual environments, and the files worth reading. It writes nothing. |
| [Settings writer](.ai-context/tools/start-up/write_settings.py) | No argument to check, or `--approve` alone to write; it refuses any other, with exit code 2. It reads one fixed proposal, `tasks/start-up-proposal.md`. | Writes a new project's settings: `.ai-context/project.json`, three sections of `CLAUDE.md`, and the first `Written:` line of the session record, then a marker file, `started`, in `.ai-context/`. It writes once only, and refuses a bad proposal with exit code 1, writing nothing. Without `--approve` it prints what it would write. |
| [Template script](.ai-context/tools/template/template.py) | `manifest`, `install <project>`, `update <project> [--approve <path>]...` or `uninstall <project> [--apply]`, run by you from a checkout of this repository. Never installed into a project. | Installs the template into a project, updates it, or takes it out. `manifest` rebuilds [the manifest](.ai-context/manifest.json) from the template's files. See [Adopting it](#10-adopting-it). |

**The approved-tools list.** [`APPROVED.md`](.ai-context/tools/APPROVED.md) is the complete list of
commands the main session may run. It ships with four rows, the inventory, the settings writer's
check form, the suite runner and the cost summary, whose last cell reads `granted by install`:
running install is your grant of them, so they carry no name and date of yours, and a test holds
each to the text the template ships. The cost summary is the one that reads outside your project:
for each session your plan's log names, it reads that session's transcripts from
`~/.claude/projects/` on your machine, in whichever project folder holds them, so installing grants
the main session that read without a prompt. Its output is numbers and short identifiers, never
transcript text. To add a row of your own, you write it in the table with the approver named in the
project settings and the date in its last cell, and add its rule to the allow list in the harness
settings. The template script is never on it. You run install, update and uninstall yourself,
because update's approval of a protected file is a flag passed by whoever runs it, and a session
that could run the script could approve its own change.

**The project settings,** [`.ai-context/project.json`](.ai-context/project.json): `code_dirs`, your
code folders; `interpreter`, the command that starts your Python; `approver`, the name written in
an approval; `invariants_heading`, the heading in `CLAUDE.md` that opens your invariants; and
`strategist_documents`, your own files and folders the main session may edit.

**The harness settings,** [`.claude/settings.json`](.claude/settings.json):

* `agent` runs the main session as the architecture-strategist.
* A session-start hook, on start-up, clear, compact and resume, prints `SESSION.md` and then the
  session's id.
* A hook before every Edit, Write or NotebookEdit runs the edit guard.
* The deny list holds `SendMessage` and the plain forms of `git add -A`, `git stash` and
  `git push`. The allow list holds the rules of the four rows granted by install.
* The environment turns off telemetry, error reporting, the feedback survey and non-essential model
  calls.

---

## 10. Adopting it

You adopt it with one script, [`template.py`](.ai-context/tools/template/template.py), run from a
checkout of this repository against your project's folder. It has four commands: `install`, once;
`update`, to take a newer version; `uninstall`, to take it out; and `manifest`, which rebuilds the
template's own file list and is for whoever maintains the template. Run it yourself, from a
terminal (see [Tools and settings](#9-tools-and-settings) for why no session runs it).

Each command decides everything before it writes anything. Exit code 0 means it finished; 2, that
its command line was wrong, and it wrote nothing; 3, that a check after writing failed (install and
update only). Exit code 1 means it refused or stopped and wrote nothing, unless it printed a Python
traceback: an error such as a file another program holds open also exits 1, and may come after some
writes, so run `git status` in your project and commit or revert what it shows.

### What each file becomes

* **Seed:** `CLAUDE.md`, `pytest.ini`, and under `.ai-context/` the files `project.json`,
  `SESSION.md`, `principles/rules.md`, `principles/log.md`, `open-work.md`, `ideas/log.md` and
  `tools/APPROVED.md`.
  Install copies a seed only where your project has none, and update never writes one.
  `open-work.md`, `SESSION.md` and `ideas/log.md` are installed empty, from their empty forms in
  the template script's folder: [open-work](.ai-context/tools/template/open-work-seed.md),
  [session record](.ai-context/tools/template/session-seed.md) and
  [ideas log](.ai-context/tools/template/ideas-log-seed.md).
* **Merged:** [`.claude/settings.json`](.claude/settings.json) and `.gitignore`, merged into your
  own as described under Install.
* **Not installed:** this README, the licence, the template script's folder, and the tests named
  `test_template_*.py`, which check the template itself.
* **Managed:** every other file. Install copies it and update replaces it. Each is listed with its
  checksum, and the template's version, in
  [`.ai-context/manifest.json`](.ai-context/manifest.json).

In your project, install leaves its record at the same path: the template's list, what install
added to your own files, and each managed file your project already held with the template's
content, line endings aside, which install therefore did not write. Update and uninstall work from
that record.

### Before you install

* Your project's folder must be the top of a git work tree with nothing uncommitted and no
  untracked file, so that git can undo the install. Ignore what should stay untracked, such as
  `.venv/`, and commit that first.
* The hooks need an interpreter that exists, and install checks for it before it finishes. The
  seed names `.venv/Scripts/python.exe`, a Windows path inside your project. To use another,
  commit your own `.ai-context/project.json` first, with all five settings listed under
  [Tools and settings](#9-tools-and-settings): install keeps your file and writes its interpreter
  into the hook commands, and into the rows it grants and their rules. A command on your path, such as `python`, works too.

Run install from a terminal, into a project with no `.ai-context/project.json` of its own, and
when the interpreter the seed names is neither a file in your project nor a command on your path,
install stops to ask before it writes anything. It lists the virtual environments at the top of
your project, and asks which interpreter to use: a path inside the project, an absolute path or a
command on your path, written with forward slashes. It then shows the change it would make and
asks for a yes. Anything but a yes, an empty answer, an interpreter it cannot find, or a path with
a backslash stops it with nothing written. On a yes it writes the seed `.ai-context/project.json`
naming your answer. Only the virtual environments at the top of your project are listed. If your
project already has its own `.ai-context/project.json` naming an interpreter that is missing,
install asks nothing and stops: it never changes that file. Run any other way, such as with its
input or output redirected, or from an agent's shell, install asks nothing and checks the
interpreter after writing.

### Install

```
python <template>/.ai-context/tools/template/template.py install <project>
```

Install refuses, and writes nothing, when your project is the template itself, already holds the
marker, holds an install record but no marker (run update instead), is not the top of a clean git
work tree, holds a managed file with different content (each is named), has settings that conflict
with the template's (a different `agent`, or an `env` key with a different value; the key is
named), or has a file where one of install's folders must go.

Otherwise it writes the managed files and seeds your project lacks; merges the settings, adding the
template's hooks, deny entries and `env` keys where they are missing and `agent` if it is absent;
when it writes the approved-tools list, which it does only if your project has none, writes its four
rows granted by install with your interpreter and adds their four rules to `allow` where missing,
and otherwise never touches `allow`; appends the `.gitignore` lines you lack; and writes its record. It then
checks the files, the settings, the project settings and the interpreter. Only if all four pass
does it write its marker, a file named `installed` in `.ai-context/`, last. If a check fails it
exits 3 with no marker: fix the cause and run update, which finishes the install.

Install does not run the suite. It prints the command that does; run it, then commit. In a project
that already had a `CLAUDE.md`, install leaves that file as it was. The rules cite sections of it
that the seed shows, and filling them in is yours.

### After you install: start-up

1. Run the suite with the command install printed, and commit what install wrote.
2. Open the project in Claude Code. If the system is new to you, run `/quick-start` and ask it
   anything.
3. Run `/start-up`. It runs the inventory, asks you about what the inventory cannot tell, and shows
   you its proposal and the settings writer's check of it: what the write would change, file by
   file. You approve, then run the write yourself, from the command it shows. It never runs that
   itself, for the same reason no session runs the template script: the flag is your approval. The
   inventory, the check and the suite runner are three of the rows install granted (see
   [Tools and settings](#9-tools-and-settings)).
4. The write changes `.ai-context/project.json`, three sections of `CLAUDE.md` and the session
   record's `Written:` line, then writes a file named `started` in `.ai-context/`, last. It runs
   once: to run start-up again, you delete that file by hand. The approver you give must match the
   regex `[^\x00-\x20,|]+(?: [^\x00-\x20,|]+)*`: words with no space, comma, pipe or control
   character, joined by single spaces.
5. `/start-up` then runs the suite. Commit what the write changed.

### Optional: settings that make a session smaller

Nothing here is switched on for you. Whether to follow any of it is your project's choice.

* **Keep `CLAUDE.md` to what the rules cite.** Every session loads it, and so does every agent a
  session deploys. The rules cite its project parameters, its invariants and its list of protected
  files. Put anything longer, such as a code map, in a document of its own, and name that document
  in the parameters.
* **Account connectors.** Connectors on your Claude account, such as Gmail or Google Drive, put
  their instructions into every session, used or not. `"disableClaudeAiConnectors": true` in
  `.claude/settings.json` keeps them out of this project. A `true` in any settings file cannot be
  undone by a `false` in another.
* **Bundled skills.** `"disableBundledSkills": true` in `.claude/settings.json` removes the skills
  that ship with Claude Code. The commands in `.claude/commands/` stay.
* **Skills synced from your account.** `"syncClaudeAiSkills": false` is not read from
  `.claude/settings.json`. Set it in your user settings, or in `settings.local.json` in `.claude/`
  for this project alone.

### Update

```
python <template>/.ai-context/tools/template/template.py update <project> [--approve <path>]...
```

Run it from a newer checkout of the template, after committing your work so that git can undo it.
For each managed file, update compares your copy with the checksum the record holds. One that is
unchanged since install is replaced with the new version. One that is missing is written. One you
have changed is a local edit: update stops, names the file, and writes nothing.

A protected file (an agent definition, the edit guard, or any test) is written, new or changed,
only with your approval. Update prints the exact diff and stops; you re-run it with
`--approve <path>` for that file, named as update printed it. An approval that matches no pending
protected change also stops the run.

Update merges the settings and `.gitignore` again, as install does. It never writes a seed,
`.ai-context/project.json` or `allow`. It deletes one kind of thing only: a hook group that
install or update added and you have not changed, when the template's hooks for that event
and matcher are no longer all in your settings, as after you change the interpreter; the
template's group then replaces it, at the end of that event's list. A file the template no
longer manages, and any other settings entry install added that the template no longer
carries, are listed and left in place. It refuses a project whose recorded version is newer
than the template's.

A project installed before the open-work list was installed empty holds the template's own rows in
its `.ai-context/open-work.md`. They cite files your project does not have, so
`tests/test_doc_references.py` fails on them. Delete every row your project did not add, or, if it
added none, replace the file with [the empty form](.ai-context/tools/template/open-work-seed.md).
Update will not do it, because the file is a seed. Uninstall will afterwards leave the file as you
edited it.

A project installed before the session record and ideas log were installed empty holds the
template's own in `.ai-context/SESSION.md` and `.ai-context/ideas/log.md`. Its session record may
list the template's plans, assessments and owed items as the project's own, and its ideas log holds
the template's ideas. Remove every row and Open line in the session record that your project did
not write, and every idea in the ideas log that it did not add, both index row and entry. If it
added no ideas, replace the log with
[the empty form](.ai-context/tools/template/ideas-log-seed.md). Update will not do it, because both
files are seeds.

### Moving your principles into two files

A project installed before the template split this file keeps its principles and decision log in
one file, `principles.md` in `.ai-context/`. The template now keeps them in two,
`.ai-context/principles/rules.md` and `.ai-context/principles/log.md`. Update writes neither and
leaves your `principles.md` as it is. Until you move, the agents read that file and the suite checks
citations of the two new files against it. Move in one commit, when you choose:

1. Copy both files from the template checkout into `.ai-context/principles/` in your project, in
   the same step. The suite reads `principles.md` only while that folder does not exist, so with
   one file alone it fails.
2. Move each principle from the section "The principles" of `principles.md` to the section of the
   same name in `rules.md`, in place of its "None yet.". Keep each as a heading `### <n>. <title>`
   with its number, and put the line `Status: active` directly under the heading.
3. Move each decision from the section "Decision log" of `principles.md` to the table of the same
   name in `log.md`, one row each:
   `| R<n> | <date> | <decision> | <why> | <decided by> | <status> | <applies to> |`.
   Write the ID plainly at the start of the row, with no strikethrough or bold, or the suite cannot
   find it. Status is `active`, or `superseded by R<m>` for a decision already marked as replaced,
   naming the decision that replaced it; remove any strikethrough from that row. Applies to is
   `all` unless the decision names the roles it binds.
4. Move each row of "Principle changes" to the table of the same name in `log.md`, as it is.
5. Replace everything in `principles.md` with this pointer, and keep the file, because your own
   files may cite it:

   ```
   # Operating principles

   Moved. The principles are in `.ai-context/principles/rules.md`, and the decision log and the
   record of principle changes are in `.ai-context/principles/log.md`.
   ```

6. Where one of your own files cites a section of `principles.md`, point it at `rules.md` (for
   "The principles") or `log.md` (for "Decision log" and "Principle changes") in
   `.ai-context/principles/`.
7. Run the suite, then commit.

What each status and column means is in `.ai-context/development-principles.md`, "Principle and
decision key".

### Removing it

```
python <template>/.ai-context/tools/template/template.py uninstall <project>
python <template>/.ai-context/tools/template/template.py uninstall <project> --apply
```

Without `--apply`, uninstall prints each thing it would remove and each it would leave, and writes
nothing. With `--apply`, it does exactly that.

It takes out only what the record says install and update added, and only while it is as they
wrote it: a managed file or a seed while its checksum still matches; a settings entry while it
holds the value written; a `.gitignore` line by its text; a settings file or `.gitignore` that
install wrote whole, once nothing else is left in it; and a folder, only once uninstall has
emptied it. A managed file your project already held with the template's content, line endings
aside, when install ran or when update first managed it, is yours: uninstall leaves it, whatever it
holds now. The marker and the record go last. Protected files need no approval here: running
uninstall is the approval. What it leaves, it lists with the reason: a file your project held before
install, a file or a settings entry you changed, a folder that holds something else, and a path a
removed `.gitignore` line used to cover, such as `tasks/`, which holds your plans and the session
log.

It refuses, and writes nothing, when your project has no install record, is not the top of a clean
git work tree, is the template, or has a record, settings or `.gitignore` it cannot read. A record
that names a path outside your project counts as one it cannot read. Uninstall never commits. If
it stops partway, commit or revert the partial result, then run `uninstall --apply` again: what is
already gone is skipped.

Install followed by uninstall, with or without an update between, leaves each project its tests
build byte-identical to how it was. The script's docstring states the limits, among them that a
settings file laid out in another way comes back in a two-space layout.

---

## 11. Licence

MIT. See [LICENSE](LICENSE).
