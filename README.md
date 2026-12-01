# `contraccord`

For when you can't review every AI-generated diff. `contraccord` coordinates coding agents under human-approved plans: independent reviewers verify changes, safeguards are tested against deliberate violations, and the planning session cannot edit code. You retain control at defined milestones. Repository template, with install, update and uninstall.

---

## 1. Overview

`contraccord` is a development system for one person who has AI coding agents write the code of a
long-lived project. It is not a program you run. It is a set of files kept in your repository
beside your code: written rules, six agent definitions, nine commands, a few small scripts, the
hooks and permission rules that hold some of the rules mechanically, and tests that check those
rules stay in place.

Its starting point is that an agent's report is a claim, not evidence. Each change is written by
one agent and checked by the test suite and by a second agent that did not write it, inside a plan
you approved. The agent you talk to plans the work and settles disagreements between the others,
but it cannot edit code and it decides nothing.

**The name.** `contraccord` is a coined name drawing on *contra* (challenge and independent
scrutiny) and *accord* (agreement and cooperation). Its inspiration began with *Nullius in verba*,
the Royal Society's motto, roughly "on the word of no one." The idea is **aligned in purpose,
independent in judgment**: agents cooperate on shared work, but independent checks determine
whether it is accepted.

**Contents:**  
[2. The problem](#2-the-problem)  
[3. How it works](#3-how-it-works)  
[4. Key features](#4-key-features)  
[5. Repository structure](#5-repository-structure)  
[6. Commands](#6-commands)  
[7. Agents](#7-agents)  
[8. Tools and settings](#8-tools-and-settings)  
[9. Requirements](#9-requirements)  
[10. Adopting it](#10-adopting-it)  
[11. What it is not](#11-what-it-is-not)  
[12. What the surveys did not find elsewhere](#12-what-the-surveys-did-not-find-elsewhere)  
[13. Licence](#13-licence)  

---

## 2. The problem

When agents write most of the code, you can no longer read every change, and an agent saying it
tested something is not a test. The rules here are written against three ways this goes wrong:

* a test is written that cannot fail, so a broken protection looks proven;
* the agent that wrote a change is also the one that reports it correct;
* the agent you talk to starts doing the work itself, so nobody checks that work.

`contraccord` answers each with a rule and, where it can, a mechanism:

* a protection counts as proven only when a deliberate break of it makes a test fail;
* whoever writes a change does not review it, and the reviewer gets the change, not the author's
  reasoning;
* the session that plans cannot edit code, and a hook refuses its edits.

---

## 3. How it works

The rules use a few words of their own. Each is defined here where it first appears.

**You are the owner.** The rules call the person who sets direction, approves plans and rules on
questions the owner. The agents propose; only you decide.

**The main session is the architecture-strategist.** The session you talk to runs as an agent
named `architecture-strategist`. It turns your direction into plans, deploys the other agents, and
settles their disagreements. Inside the repository it may edit only the rules documents and the
documents your project lists, and a hook enforces that.

**Work is planned at three levels.** A *plan* covers one topic, such as a feature. Its *root index*
divides it into *milestones*. Each milestone has its own plan, divided into *slices*, each sized
for one run of a coding agent. Before a slice is coded, a planner agent writes its *kickoff*: the
files it changes, the checks to run and the result each should give. Plans live in
`tasks/<topic>/`, a folder git ignores.

The levels set where you are asked: you approve the root index and each milestone's plan, and
that approval is the go for every slice in the milestone, so you do not approve each change one by
one. Each slice is sized for one fresh coding agent to finish in one run, and its kickoff is
written once the slices before it have closed, against the files as they then stand, not against
the plan's wording.

**You approve at fixed points.** You approve the root index. For each milestone you give
permission to write its plan, approve that plan, and close the milestone after its final review.
Between those points the work goes on without you, slice after slice. It stops early only on an
*escalation*, when one of four named triggers fires. The main session then records where the work
stands, reports to you and waits for your ruling. The four triggers are:

1. **A change of direction.** Something found in a slice would change a milestone's objective or
   what counts as done, or the topic's goal, end state or list of milestones.
2. **An assumption nobody has measured.** An analysis agent or a kickoff cannot go on without
   assuming something it has not measured, and the result depends on it. You hear of it before
   anything is built on it.
3. **Anything unexpected that is more than trivial.** A surprise is *trivial* only when all four of
   these hold: the main session can resolve it inside the approved plan; no slice's objective,
   files or what counts as done changes; nothing unmeasured is assumed; and you would not
   plausibly have ruled differently. The main session resolves a trivial one itself, records it,
   and lists it for you at the next scheduled stop, the milestone's close. Anything else comes to
   you.
4. **A decision you keep.** It changes what your project's `CLAUDE.md` names as live risk; it costs
   money, creates an account, or needs your credentials or an administrator prompt; it is hard to
   reverse or faces the public; two principles genuinely conflict; or it changes how the system
   fundamentally operates.

When in doubt, it comes to you.

**Each slice runs the same way, with a fresh agent at each step:**

```mermaid
flowchart TD
    A["the milestone's plan, approved by you"]
    B["a planner writes the slice's kickoff"]
    C["the main session checks it and gives the go"]
    D["a coder writes the code and its tests, runs the checks, commits once"]
    E["a reviewer audits the commit against the kickoff"]
    F["the next slice"]
    A --> B --> C --> D --> E --> F
```

No agent is resumed or messaged after it reports. A resumed agent carries its whole prior context
into every call, and how that context is compacted cannot be managed from outside the agent, so the
only way to control what an agent carries is to deploy a fresh one each time, briefed from the files
on disk. The suite decides: a failing suite blocks a change, and a test is never
weakened to let a change pass.

**A protection must be shown able to fail.** A *protection* is a test that guards a rule. A
*mutation* is a deliberate break of what that test guards, made on a copy of the repository. For
each protection a slice adds or relies on, the kickoff names one mutation per clause of the rule
(a rule containing "and" or "or" has at least two clauses). The coder runs each before committing
and reports which assertion failed and on what value, and the reviewer runs them again.

**Some files are protected.** The agent definitions, the list of commands the main session may run,
the project settings file, every test whose docstring states an invariant, and the files your
project adds to the list change only with your explicit approval. For a change to be applied
exactly as you approved it, you approve the text itself: a coder applies it word for word, and a
reviewer checks that the commit is that text.

**Where the work stands is written down.** [`SESSION.md`](.ai-context/SESSION.md) says where all
work stands, in one screen. A hook prints it at the start of every session. `/checkpoint` writes
it at each point the loop names, and `/resume-plan` checks it against git and the running agents
after the session is cleared or compacted.

The full loop, step by step, is in [`.ai-context/loop.md`](.ai-context/loop.md).

A longer account of the system, written as a page to open in a browser, is
[`docs/contraccord.html`](docs/contraccord.html).

---

## 4. Key features

* **Roles that do not overlap.** Six agents, each with one job: plan, write a slice's kickoff,
  code, review, research, and size an idea. See [Agents](#7-agents).
* **An edit guard on the main session.** A hook refuses the main session's edits to code, tests
  and scripts inside the repository. Its stated limits are in its docstring; a file written through
  the shell is one of them.
* **Fresh agents only.** The one tool that continues a finished agent, `SendMessage`, is denied in
  the settings, and a test keeps the deny in place.
* **Independent review.** The reviewer audits the diff against the kickoff and the invariants. It
  receives the work, not the coder's reasoning, and re-runs the suite and the mutations itself.
* **One mutation per clause** for every protection a change adds or relies on, run before the
  commit and again in review.
* **Tests that guard the rules themselves.** They fail if the deny rules, the approved-tools list,
  the session settings, the edit guard or the session record drift from what the rules say, or if a
  rules document cites a file or section that does not exist.
* **A default-deny tools list.** The main session runs only the commands listed in
  [`.ai-context/tools/APPROVED.md`](.ai-context/tools/APPROVED.md). It ships with four rows that
  running install grants: the inventory, the settings writer's check, the suite runner and the cost
  summary. Every other row is your dated approval of one command with one behaviour.
* **Git guardrails.** The settings deny the plain forms of `git add -A`, `git stash` and
  `git push`, and every agent definition forbids bulk staging and stashing in every form.
* **Named escalation triggers** and a written test for "trivial": the work stops for you only on a
  named trigger, and each trivial ruling is listed for you at the next scheduled stop.
* **Exact-text approval** for changes to protected files.
* **A session record with a fixed schema.** At most 40 lines, checked by the suite.
* **An ideas log.** Each idea is triaged before any plan: worth a plan, worth bundling with others,
  or recorded with a trigger to revisit it. Rejected ideas stay, with their reason.
* **A writing standard** for every report: each problem says how it arises, what it costs and
  whether it changes the design. `/elaborate` explains any item for a reader who has not followed
  the work.
* **A cost estimate per plan step,** from the session transcripts, at plan close.
* **One settings file for your project's values,**
  [`.ai-context/project.json`](.ai-context/project.json), read through one reader that refuses a
  broken file.

---

## 5. Repository structure

```
contraccord/
  .ai-context/
    README.md                  entry to the rules: roles, protected files, proving a protection
    loop.md                    the development loop and your approval points
    plans.md                   what a plan holds and where its files go
    routing.md                 how a topic moves from idea to plan, and its records
    session-record.md          the schema of the session record
    development-principles.md  three principles, and when a decision goes to you
    principles.md              your project's principles and decision log (seed)
    SESSION.md                 where the work stands (seed)
    open-work.md               work waiting on you or on a trigger (seed)
    project.json               your project's settings (seed)
    manifest.json              the files install copies, with their checksums and the version
    ideas/                     the ideas log (seed) and its rules
    templates/                 templates for plan documents, and the writing standards
    tools/                     the scripts, and the list the main session may run (seed)
      template/                install, update and uninstall (not installed)
  .claude/
    agents/                    six agent definitions
    commands/                  nine commands
    settings.json              hooks, permissions and environment (merged)
  docs/                        a page explaining the system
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

## 6. Commands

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

## 7. Agents

Each agent is a file in [`.claude/agents/`](.claude/agents/). The model is the one its definition
names.

| Agent | Model | What it does |
|:--|:--|:--|
| [`architecture-strategist`](.claude/agents/architecture-strategist.md) | `opus` | The main session. Writes the root index and each milestone's plan, deploys the other agents, settles their disagreements and keeps the session record. Decides nothing, edits no code, tests or scripts, and runs only the approved commands. |
| [`planner`](.claude/agents/planner.md) | `opus` | Writes one slice's kickoff: the files, the gaps between the plan and the code on disk, the checks and the mutations. Writes no code. |
| [`coder`](.claude/agents/coder.md) | `sonnet` | Carries out one slice against its kickoff, writing the code and its tests together, and runs the named mutations before it commits. |
| [`reviewer`](.claude/agents/reviewer.md) | `sonnet`, effort medium | Audits one slice's commit against its kickoff, or a milestone's whole diff against its plan, and against the invariants. Gets the work, not the coder's reasoning. |
| [`research-reviewer`](.claude/agents/research-reviewer.md) | `opus` | Surveys outside sources when a decision needs evidence from beyond the repository. Returns cited findings, never a recommendation to act. |
| [`impact-analyst`](.claude/agents/impact-analyst.md) | `sonnet`, effort medium | Measures what an idea would touch before any plan is written: files, invariants, protected files, tests and size. Never recommends going ahead. |

A milestone's final review runs on `opus` by an override in its brief.

---

## 8. Tools and settings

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
settings. The template script is never on
it. You run install, update and uninstall yourself, because update's approval of a protected file
is a flag passed by whoever runs it, and a session that could run the script could approve its own
change.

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

## 9. Requirements

* Claude Code, which loads the agents, commands, hooks and permission rules from `.claude/`.
* Python 3 with pytest. The tests and the tools use only pytest and the standard library. Used with
  Python 3.14.
* git. Install and uninstall call it to check that your project is a clean work tree. The suite lists the files it scans with git, so it runs only in a git work tree.
* Windows. The tests and the install, update and uninstall commands have been run on Windows
  only; macOS and Linux are untested. The hooks run the interpreter named in
  `.ai-context/project.json`, which ships with a Windows path. [Adopting it](#10-adopting-it)
  says how to name your own before installing.

---

## 10. Adopting it

You adopt it with one script, [`template.py`](.ai-context/tools/template/template.py), run from a
checkout of this repository against your project's folder. It has four commands: `install`, once;
`update`, to take a newer version; `uninstall`, to take it out; and `manifest`, which rebuilds the
template's own file list and is for whoever maintains the template. Run it yourself, from a
terminal (see [Tools and settings](#8-tools-and-settings) for why no session runs it).

Each command decides everything before it writes anything. Exit code 0 means it finished; 2, that
its command line was wrong, and it wrote nothing; 3, that a check after writing failed (install and
update only). Exit code 1 means it refused or stopped and wrote nothing, unless it printed a Python
traceback: an error such as a file another program holds open also exits 1, and may come after some
writes, so run `git status` in your project and commit or revert what it shows.

### What each file becomes

* **Seed:** `CLAUDE.md`, `pytest.ini`, and under `.ai-context/` the files `project.json`,
  `SESSION.md`, `principles.md`, `open-work.md`, `ideas/log.md` and `tools/APPROVED.md`.
  Install copies a seed only where your project has none, and update never writes one.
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
  [Tools and settings](#8-tools-and-settings): install keeps your file and writes its interpreter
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
   [Tools and settings](#8-tools-and-settings)).
4. The write changes `.ai-context/project.json`, three sections of `CLAUDE.md` and the session
   record's `Written:` line, then writes a file named `started` in `.ai-context/`, last. It runs
   once: to run start-up again, you delete that file by hand. The approver you give must match the
   regex `[^\x00-\x20,|]+(?: [^\x00-\x20,|]+)*`: words with no space, comma, pipe or control
   character, joined by single spaces.
5. `/start-up` then runs the suite. Commit what the write changed.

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

## 11. What it is not

* **Not measured against another way of working.** It claims no gain in speed, cost or the time you
  spend reviewing.
* **Not for a team.** It is built for one owner, not for a team or an organisation.
* **Not a proof that you approved something.** The agent that receives your approval writes the
  record of it, and nothing checks that record against what you said.
* **Not as broad as others in the field.** It has no review by another vendor's model, no parallel
  worktrees, no support for other agent hosts, no dashboards or telemetry of agent runs, and no
  scenario tests for its rules.

---

## 12. What the surveys did not find elsewhere

Before this page was written, three surveys compared the system with what already exists, so that
its public description would not claim as new something other projects already do. The system's
`research-reviewer` agent ran them on 2 November 2026, while publishing the system as a template
was being assessed:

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
are not published. They are agents' reports, and by the system's own starting point an agent's
report is a claim, not evidence, so each row names the files where you can check the trait for
yourself.

Each row below is a trait not found among those surveyed. The Survey column names the survey, or the
surveys, that did not find it.

| What it does | Survey | Where it is |
|:--|:--|:--|
| Every protection a change adds is shown able to fail. Each clause gets its own mutation, run before commit, reported with the assertion that failed and on what value, and run again by the reviewer. | The landscape survey | `.ai-context/README.md`, `.ai-context/plans.md`, `.ai-context/templates/kickoff.md` |
| Tests guard the system's own rules. They fail if the deny rules, the approved-tools list, the session settings or the edit guard drift from what the rules say. | The landscape survey | `tests/test_git_deny_rules.py`, `tests/test_approved_tools.py`, `tests/test_settings_guard.py`, `tests/test_strategist_edit_guard.py` |
| No agent is ever resumed. The harness denies the one tool that continues a finished agent, and a test keeps that rule in place. | The landscape survey; the context survey | `.claude/settings.json`, `tests/test_subagent_freshness.py` |
| The session that orchestrates is defined as deciding nothing: it plans and adjudicates, and the owner decides. A hook also refuses its edits to anything but its listed documents. An orchestrator barred from editing was found in a few projects; one also stripped of decisions was not. Measured on Windows only. | The human-in-the-loop survey | `.ai-context/README.md`, `.claude/agents/architecture-strategist.md`, `.ai-context/tools/strategist-edit-guard/strategist_edit_guard.py` |
| Protected files can be approved word for word. The owner approves the exact text, a coder applies it exactly, and a reviewer checks that the diff is that text. | The human-in-the-loop survey; the landscape survey | `.ai-context/plans.md` |
| "Trivial" has a written test of four conditions, and every trivial ruling is listed for the owner at the next scheduled stop. | The human-in-the-loop survey | `.ai-context/loop.md` |
| Plans have three levels, a root index, a milestone plan and a slice kickoff, each written by one role. | The landscape survey | `.ai-context/loop.md`, `.ai-context/templates/index.md`, `.ai-context/templates/plan.md`, `.ai-context/templates/kickoff.md` |
| Rejected ideas are kept with their reason, in a log with classes and revisit triggers, so they are not proposed again. | The landscape survey | `.ai-context/ideas/rules.md` |
| Every report follows one writing standard: each problem says how it arises, what it costs, and whether it changes the design. | The landscape survey | `.ai-context/templates/writing.md` |
| A reset is reconciled, not trusted. On resume, every agent the record names is marked found or lost, and work it had not reported is treated as unverified. Whether it is safe to clear depends on whether an agent is still running. | The context survey | `.claude/commands/resume-plan.md`, `.claude/commands/checkpoint.md` |

---

## 13. Licence

MIT. See [LICENSE](LICENSE).
