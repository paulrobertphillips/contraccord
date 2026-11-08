# Writing standard

**What this is about.** The rules for how an agent writes any Markdown file the owner or another agent
will read: plans, briefs, reviews, reports. It covers every `.md` file written from now on; closed
documents are not rewritten.

**Why it matters.** The owner decides from these files, and cannot judge a problem without
knowing what it is, how often it happens and what it costs. A rare edge case can then read like a
flaw in the design.

**What is being done.** Each document opens with a short plain summary, says in words what ids
stand for, and states how every problem it raises arises, what it costs and whether it changes the
design.

**Expected outcome.** A reader with no other file open can say what the document is about, why it
matters, what is being done, what should result, and how likely each problem is.

## The summary

Every document opens with four parts, named exactly: **what this is about**, **why it matters**,
**what is being done**, **expected outcome**. Write it for a reader with no other file open.
Everything after it keeps its existing sections, order and identifiers. The summary is an addition,
never a rewrite of what agents use.

Two files keep a fixed schema and need no summary: `.ai-context/SESSION.md`, and the Resume
section of a plan's `index.md` (`.ai-context/session-record.md`, "The session record"). Every session reads
them, and a summary would grow the one file whose size is meant to stay flat. A report written
from them, such as the one `/checkpoint` ends with, still opens with a summary.

## Identifiers

In the summary, a finding id, rule number, decision id or line reference never carries meaning on
its own. Say the thing in words and put the id after it if it helps lookup. Below the summary,
identifiers are fine.

## Every problem, risk or escalation

State three things, each as a labelled line:
- **How it arises**, as exactly one of: *happens in normal use*;
  *happens only in an unusual but real situation*; *happens only from input nothing produces today*.
- **What it costs** if it does happen.
- **Design or edge**: whether it changes the design or is a guard at the edge.

Reviewers keep their existing severity labels (must fix, worth considering, and so on) and add
these three statements beside them. An escalation carries the three statements forward from the
finding it escalates, and says so if it changes any of them.

For a fault in a document, *how it arises* still takes one of the three categories, chosen by when
a reader or writer meets it; and *design or edge* says whether fixing it changes a recorded decision
or rule (design) or only the wording (edge).

## Worked example

**Before.** An invented slice review of a log-rotation script, finding W1:

> **W1. The size check lets a limit of zero through, which the kickoff says is refused.**
> `rotate.py:41-44`. The check is exactly the ruled form: one `size > limit` comparison. But
> nothing refuses a limit of zero, and `_read_limit` (`:18-22`) accepts one from the settings
> file. [...] Only a test fixture writes a zero, and the older code already rotated on every
> write when the limit was zero (`limit=0` rotated at the parent), so this is an existing gap
> that the new check keeps, not a new reachable failure. Adding `limit > 0` to the reader would
> make the code match the kickoff's sentence, but it changes the ruled check, so it is the
> owner's call, not a coder's. [...]

**What is wrong with it.** The headline reads as a contradiction in the design. The one fact that
decides it, that only made-up input reaches this, sits mid-paragraph, and the closing escalation
does not carry it. The note that took it to the owner dropped it.

**After.**

> **The log rotation accepts a size limit of zero, and then rotates the log on every write**
> (W1, worth considering).
> - **How it arises:** happens only from input nothing produces today. The install step never
>   writes a zero limit; only a test fixture does.
> - **What it costs:** a new log file on every write, instead of one each time the limit is
>   reached, until the limit is corrected. Nothing else reads the rotated files.
> - **Design or edge:** a guard at the edge. Refusing a zero limit when the settings are read
>   closes this case, and the same gap the older code already had. It adds a refusal the owner
>   did not approve, so it is the owner's call.
>
> Detail, unchanged below the summary: `rotate.py:41-44`; probe `limit=0` accepted, and ten
> writes made ten files.
