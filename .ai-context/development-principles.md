# Development principles

**What this is about.** The three principles that govern how this development system works, and
where a decision goes when they do not settle it.

**Why it matters.** The development roles decide routine questions by applying these, and the rules
files cite them by number.

**What is being done.** The three principles, each with what established it, then the key to the
project's own principles and decision log, then the pointer to the escalation triggers.

**Expected outcome.** A role settles a routine question from here, or knows that it goes to the
owner.

A change to one of these is recorded in `.ai-context/principles/log.md`, "Principle changes".

---

## The principles

### 1. Three cycles without convergence means rethink, not patch
If planning, coding and reviewing go around three times on the same problem
without reaching a stable result, stop. Work on that problem pauses, and the
approach is reassessed together with the owner before anything else is built —
rather than another round of small fixes. Slower and careful beats the shortest
path to something that only looks solved. Inside a plan, this stop is `.ai-context/loop.md`,
loop step 9, trigger 3: a third review round on one slice goes to the owner.

**Two kinds of cycle, and only one of them triggers this.**
A cycle spent disagreeing about *what to build* is non-convergence: it stops work
and comes to the owner, as above. A cycle spent proving that correct code is actually
load-bearing — the reviewer breaks it, no test fails, the test is strengthened —
is **proof debt**, and it is mechanical. It is reported to the owner, not escalated,
and it is bounded by the stopping rule below instead of by a cycle count.
Every finding in the two plans that prompted this was the second kind:
the code was right every time, and what was missing was a test that could fail.

**The stopping rule for proof debt.** A surviving mutation earns another round
only if it **reinstates a hole that has actually been measured**. A mutation that
requires a code shape nobody would write is recorded with its measurement and
left. Without this line, proof-ratcheting never ends, because one more mutation
can always be imagined.
Worked examples, both measured: adding `Everyone:F` to the grantee list reinstates a hole found on
the host that morning, a secrets file readable by every local user, so it earned a round; adding a
*second, separate* `icacls` call that re-widens the file is a shape nobody writes, so it is recorded
and left.

**A third class: divergence.** The two kinds above both count rounds on a
problem already known. A gap found *between what a plan says and what the code does* is cycle
one of a new problem, so neither bounds it — and chasing one at the moment of discovery is how
a session runs for hours with nothing reportable in it. A divergence is **written into the
plan where it belongs and executed in plan order.** It is never chased where it is found.
Whether work goes on or stops is `.ai-context/loop.md`, loop step 9: a trivial resolution is
recorded and work continues, and anything more goes to the owner as an escalation trigger.

### 2. A chokepoint and a scanner, not discipline at every call site
A rule that must be remembered will eventually be forgotten. Where a hazard has a boundary —
anything leaving the process, any credential, any clock the system depends on — there is **one**
place it passes through, that place protects itself, and **a test proves it is the only path**.
The test is what makes this structural rather than aspirational: without it, "there is one
chokepoint" is just another rule to remember. Prefer making the unsafe thing impossible over
forbidding it.
**The coder proves it, not the reviewer.** The coder runs the slice's named mutations before
committing, and the reviewer then verifies rather than discovers. The procedure is
`.ai-context/loop.md`, loop step 6. Every fix-up round in the two plans that prompted this existed
because the mutation was run after the commit instead of before it.

*Established by:* a test that fails if any file outside the classified clients imports a network
module, which is why a script could not open its own connection. Argued for by three leaks that each
came from a second copy of a protected path: a provider's raw error text reaching an email body,
comments in an example settings file that would have become values, and a guarded clock that was
guarded in one of three places. A research review reached the same conclusion from outside evidence:
*"a defence which must be invoked will eventually not be"*.

### 3. Simple and defensible first; write down how it improves later
Every new unit of work starts as the simplest version that is **explainable and defensible**.
- **Explainable:** one sentence says what it does.
- **Defensible:** every output traces to a source, and its known limits are stated next to it.

The same proposal names how the work could expand or improve later, and each such item is written
down, never built today.

- **The architecture-strategist proposes the simple version first,** out of habit and before anyone
  asks. A plan opens with it: what is built now, its one-sentence definition, and its stated limits.
  The plan's deferred-work section holds the improvements that are named but not built:
  "Deferred work" in the root index, "Deferred or follow-on work" in a milestone's `plan.md`
  (`.ai-context/templates/`).
- **Before any amendment, fix round or new case, ask: does this change a decision the system makes
  today?** If not, it goes to deferred work (or `.ai-context/ideas/log.md` when it outlives the plan), and work moves
  on. Two cases are recorded, not built:
  - a case unreachable with today's data or configuration;
  - a refinement whose added value shrinks with each round.
- **Rigour scales with what a wrong answer costs.** The project's invariants, and anything that
  changes live risk (`CLAUDE.md`, "Project parameters"), keep their full rigour, because a wrong
  figure there is real harm or corrupted history. A development tool or an estimate needs a
  defensible signal, not an accounting-grade figure, and those invariants are not stretched to cover
  it.
  - This principle governs **how much is built**. It never governs what is safe: it relaxes no
    invariant and no protected surface.
- **The simplest honest handling of an uncovered case is an error that names it.** A case the
  design does not cover raises a clear error, and the fix is to extend the design later. It is
  never handled by a speculative branch built today.

How this sits with the others:
- Development principle 1 bounds rework on a problem already found.
- This principle bounds the scope a problem is allowed to grow into in the first place. A
  divergence (development principle 1) that adds scope rather than correcting it is recorded as
  deferred work by default.

*Established by:* a cost tool that grew to more than ten development steps with repeated fix rounds,
all to produce one script and one rates file. Each amendment there was locally justified by an
invariant written for an accounting record, which a development tool is not. The
architecture-strategist applied that standard at every adjudication, so part of the growth is its
own.

---

## Principle and decision key

The project's own principles are in `.ai-context/principles/rules.md`. Its decision log, and the
record of changes to its principles, are in `.ai-context/principles/log.md`. They are written like
this:

- **A principle** is a heading, `### <n>. <title>`, with the line `Status: active` or
  `Status: inactive` directly under it. One with no status line is active.
- **A decision** is one row of the log, and its ID is `R<n>`. Its **Status** is `active`, `inactive`
  or `superseded by R<n>`, which names the decision that replaced it.
- **Inactive** means kept for the record only: an agent does not apply an inactive principle or
  decision. Nor does it apply a superseded decision; it applies the one that replaced it.
- **Applies to** names the roles a decision binds, as README, "The roster" names them, or `all`.
  Write `all` when unsure.
- **Who changes a status.** Only the owner makes a principle inactive. Whoever records a decision
  that replaces another updates the old row in the same edit.

---

## When a decision goes to the owner

What goes to the owner is stated once: `.ai-context/loop.md`, loop step 9, "Escalation triggers".
Everything else is decided under these principles and `.ai-context/principles/rules.md`, "The
principles", and logged in `.ai-context/principles/log.md`, "Decision log".
