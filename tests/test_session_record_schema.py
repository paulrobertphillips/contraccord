"""The session record keeps the layout the development contract states for it.

`.ai-context/SESSION.md` is the first file every session reads, and a resume decides where to
pick up from its open step and its `Written:` line. Until this file existed nothing checked that
the record still followed its schema, and it drifted: 72 lines against a stated 40, a `Written:`
paragraph that grew into a 25-line history, and open steps in forms the contract does not list.
A malformed open step or an unknown reason sends a resume to the wrong place, silently.

The schema is read, not copied. Headings, reasons, table headers, the line limit and the width
limit come from the fenced block and prose of `.ai-context/session-record.md`, "The session record".
Phases come from the two chains in `.ai-context/templates/plan.md`, "Slices". Occasions come from
the tables in `.claude/commands/checkpoint.md`, "Occasions", and `.claude/commands/close-plan.md`,
"Occasions", and an occasion is in one of them only. The only copies held here are the
timestamp pattern (a placeholder is not a pattern) and the open-step grammar (the README lists it
in prose); the grammar's literals are pinned back to the README so a rename there fails here.

Each source check fails when its source is missing, so an empty parse cannot pass. Every clause
of every predicate has an in-memory case: the real SESSION.md changes at each checkpoint and
exercises one branch at a time, so a clause it never shows would otherwise be unpinnable.

The file's repo root comes from this module's own location, so a copy of the tree is tested
against its own files.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / ".ai-context" / "session-record.md"
SESSION = ROOT / ".ai-context" / "SESSION.md"
PLAN_TEMPLATE = ROOT / ".ai-context" / "templates" / "plan.md"
CHECKPOINT = ROOT / ".claude" / "commands" / "checkpoint.md"
CLOSE_PLAN = ROOT / ".claude" / "commands" / "close-plan.md"
CHECKPOINT_REL = ".claude/commands/checkpoint.md"
CLOSE_PLAN_REL = ".claude/commands/close-plan.md"
SESSION_REL = ".ai-context/SESSION.md"

# Held here because a placeholder is not a pattern; the fence says <YYYY-MM-DD HH:MM TZ>.
TIMESTAMP = r"Written: \d{4}-\d\d-\d\d \d\d:\d\d [A-Z]{2,5}"
ROLE = r"[a-z]+(?:-[a-z]+)*"

# Every literal the open-step grammar below relies on must appear backticked in the README.
LITERALS = [
    "plan drafted", "plan sent back", "mNNplan owed", "mNNplan drafted", "mNNplan sent back",
    "kickoff owed", "go owed", "fix round <n>, ", "review owed", "review returned",
    "awaiting the owner's close", "; <role> running",
]


@dataclass
class Schema:
    headings: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    plans_header: list = field(default_factory=list)
    assess_header: list = field(default_factory=list)
    max_lines: int | None = None
    max_width: int | None = None
    phases: list = field(default_factory=list)
    chains: int = 0
    occasions: list = field(default_factory=list)
    spans: list = field(default_factory=list)
    problems: list = field(default_factory=list)


@dataclass
class V:
    tag: str
    line: int
    msg: str

    def __str__(self):
        return f"{SESSION_REL}:{self.line}: {self.tag}: {self.msg}"


def _cells(line):
    s = line.strip()
    s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _readme_section(text, problems):
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.rstrip() == "## The session record"), None)
    if start is None:
        problems.append(".ai-context/session-record.md: no section 'The session record'")
        return []
    fenced = False
    body = []
    for ln in lines[start + 1:]:
        if ln.startswith("```"):
            fenced = not fenced
        elif not fenced and ln.startswith("## "):
            break
        body.append(ln)
    return body


def occasion_rows(text):
    """The first cell of each row under `## Occasions`, where that cell is backticked."""
    out, in_occ = [], False
    for ln in text.splitlines():
        if ln.startswith("## "):
            in_occ = ln.rstrip() == "## Occasions"
            continue
        if in_occ:
            m = re.match(r"\| `([^`]+)` \|", ln)
            if m:
                out.append(m.group(1))
    return out


def parse_schema(readme, template, checkpoint):
    s = Schema()
    p = s.problems
    body = _readme_section(readme, p)
    fence_at = [i for i, ln in enumerate(body) if ln.startswith("```")]
    fence = []
    if len(fence_at) >= 2:
        fence = body[fence_at[0] + 1:fence_at[1]]
        prose = body[:fence_at[0]] + body[fence_at[1] + 1:]
    else:
        prose = body
        if body:
            p.append(".ai-context/session-record.md, session record: no schema block (fenced)")
    s.spans = re.findall(r"`([^`]+)`", "\n".join(prose))
    flat = " ".join(" ".join(prose).split())

    s.headings = [ln.rstrip() for ln in fence if ln.startswith("#")]
    if len(s.headings) < 2:
        p.append(".ai-context/session-record.md, session record: schema block has no headings")
    for need in ("## Active plans", "## Active assessments"):
        if fence and need not in s.headings:
            p.append(f".ai-context/session-record.md, session record: schema block lacks {need}")

    m = re.search(r"Reason: <([^>]*)>", "\n".join(fence))
    if m:
        s.reasons = [r.strip() for r in m.group(1).split("|") if r.strip()]
    if not s.reasons:
        p.append(".ai-context/session-record.md, session record: no Reason list in the schema block")

    current = None
    for ln in fence:
        if ln.startswith("#"):
            current = ln.rstrip()
        elif ln.lstrip().startswith("|"):
            if current == "## Active plans" and not s.plans_header:
                s.plans_header = _cells(ln)
            elif current == "## Active assessments" and not s.assess_header:
                s.assess_header = _cells(ln)
    if fence and not s.plans_header:
        p.append(".ai-context/session-record.md, session record: no Active plans header in the schema block")
    if fence and not s.assess_header:
        p.append(".ai-context/session-record.md, session record: no Active assessments header in the schema block")

    m = re.search(r"At most (\d+) lines", flat)
    if m:
        s.max_lines = int(m.group(1))
    else:
        p.append(".ai-context/session-record.md, session record: no stated length ('At most N lines')")
    m = re.search(r"longer than (\d+) characters", flat)
    if m:
        s.max_width = int(m.group(1))
    else:
        p.append(".ai-context/session-record.md, session record: no stated width ('longer than N characters')")

    t = " ".join(template.split())
    chains = re.findall(r"(?:A slice moves through these phases|Its phases are): (.*?)\. ", t)
    s.chains = len(chains)
    if s.chains != 2:
        p.append(f".ai-context/templates/plan.md, Slices: phase chains found {s.chains}, expected 2")
    phases = {"kickoff owed", "go owed"}
    for chain in chains:
        for item in (x.strip() for x in chain.split("→")):
            if item.startswith("(") or item == "closed" or not item:
                continue
            phases.add(re.sub(r"\s*\(.*\)$", "", item))
    s.phases = sorted(phases, key=len, reverse=True)

    s.occasions = occasion_rows(checkpoint)
    if not s.occasions:
        p.append(".claude/commands/checkpoint.md, Occasions: no occasion rows")
    return s


def literal_problems(s):
    return [
        f".ai-context/session-record.md, session record: literal `{lit}` not backticked there"
        for lit in LITERALS
        if not any(lit in span for span in s.spans)
    ]


def occasion_problems(s):
    return [
        f".claude/commands/checkpoint.md: occasion `{o}` is not among the README's reasons {s.reasons}"
        for o in s.occasions
        if o not in s.reasons
    ]


def close_plan_problems(s, close_plan):
    rows = occasion_rows(close_plan)
    if not rows:
        return [f"{CLOSE_PLAN_REL}, Occasions: no occasion rows"]
    return [
        f"{CLOSE_PLAN_REL}: occasion `{o}` is not among the README's reasons {s.reasons}"
        for o in rows
        if o not in s.reasons
    ]


def shared_occasion_problems(s, close_plan):
    return [
        f"occasion `{o}` is in both {CHECKPOINT_REL} and {CLOSE_PLAN_REL}"
        for o in occasion_rows(close_plan)
        if o in s.occasions
    ]


def _step_regex(s):
    phase = "|".join(re.escape(x) for x in s.phases)
    forms = [
        r"plan (?:drafted|sent back)",
        r"m\d\dplan (?:owed|drafted|sent back)",
        rf"m\d\ds\d\d — (?:fix round \d+, )?(?:{phase})",
        r"m\d\d — (?:review owed|review returned|awaiting the owner's close)",
        r"step\d\d\w* — [^;]+",
    ]
    return re.compile(rf"(?:{'|'.join(forms)})(?:; {ROLE} running)?")


def _fence_free_lines(text):
    fenced = False
    for n, ln in enumerate(text.splitlines(), 1):
        if ln.startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            yield n, ln


def _section(lines, heading):
    """Numbered lines under `heading`, up to the next heading line."""
    out, on = [], False
    for n, ln in lines:
        if ln.startswith("#"):
            if on:
                break
            on = ln.rstrip() == heading
            continue
        if on:
            out.append((n, ln))
    return out


def _table_violations(content, expected, label):
    rows = [(n, ln) for n, ln in content if ln.lstrip().startswith("|")]
    if not rows:
        return [V("tables", content[0][0] if content else 1, f"no {label} table")], []
    out = []
    n0, head = rows[0]
    header = _cells(head)
    if header != expected:
        out.append(V("tables", n0, f"{label} header {header} against the README's {expected}"))
    if len(rows) > 1:
        ns, sep = rows[1]
        sc = _cells(sep)
        if len(sc) != len(header):
            out.append(V("tables", ns, f"{label} separator has {len(sc)} cells, header {len(header)}"))
        elif not all(re.fullmatch(r":?-+:?", c) for c in sc):
            out.append(V("tables", ns, f"{label} separator row is not dashes: {sc}"))
    body = []
    for n, ln in rows[2:]:
        c = _cells(ln)
        if len(c) != len(header):
            out.append(V("tables", n, f"{label} row at line {n} has {len(c)} cells, header {len(header)}"))
        else:
            body.append((n, c))
    return out, body


def _written_violations(par, lineno, s):
    out = []
    m = re.match(TIMESTAMP, par)
    if not m:
        return [V("written", lineno, f"timestamp form: expected 'Written: YYYY-MM-DD HH:MM TZ', got {par[:40]!r}")]
    rest = par[m.end():]
    if not re.match(r" by \S", rest):
        return [V("written", lineno, f"no `by <seat>` after the timestamp: {rest[:40]!r}")]
    i = rest.find(". Reason: ")
    if i < 0:
        return [V("written", lineno, "no `Reason:` after the seat")]
    tail = rest[i + len(". Reason: "):]
    matched = None
    for r in sorted(s.reasons, key=len, reverse=True):
        if tail.startswith(r):
            after = tail[len(r):]
            if after.startswith(".") or after.startswith(" ("):
                matched = r
                break
    if matched is None:
        cand = re.split(r"\.| \(", tail, maxsplit=1)[0]
        return [V("written", lineno, f"reason `{cand}` not in the README's list {s.reasons}")]
    after = tail[len(matched):]
    if after == ".":
        return out
    if after.startswith(" ("):
        depth, close = 0, None
        for j, ch in enumerate(after):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    close = j
                    break
        if close is None:
            return [V("written", lineno, f"unbalanced parenthetical after the reason: {after[:40]!r}")]
        trailing = after[close + 1:]
        if trailing != ".":
            return [V("written", lineno, f"text after the reason's parenthetical, expected '.': {trailing[:60]!r}")]
        return out
    return [V("written", lineno, f"text after the reason, expected '.' or one parenthetical: {after[:60]!r}")]


def violations(text, s):
    out = []
    lines = text.splitlines()
    free = list(_fence_free_lines(text))
    title = s.headings[0] if s.headings else "# Session record"

    if not lines or lines[0].rstrip() != title:
        out.append(V("title", 1, f"line 1 is not `{title}`: {(lines[0] if lines else '')[:40]!r}"))

    actual = [(n, ln.rstrip()) for n, ln in free if ln.startswith("#")]
    names = [h for _, h in actual]
    unexpected = [(n, h) for n, h in actual if h not in s.headings]
    missing = [h for h in s.headings if h not in names]
    if len(unexpected) == len(missing):
        for (n, h), want in zip(unexpected, missing):
            out.append(V("headings", n, f"heading `{h}` against `{want}`"))
    else:
        for n, h in unexpected:
            out.append(V("headings", n, f"unexpected heading `{h}`"))
        for h in missing:
            out.append(V("headings", 1, f"heading `{h}` missing"))
    if not unexpected and not missing and names != s.headings:
        for (n, h), want in zip(actual, s.headings):
            if h != want:
                out.append(V("headings", n, f"order differs at `{want}`: found `{h}` here"))
                break

    # Written: the first non-blank line after the title, one paragraph.
    t_idx = next((i for i, ln in enumerate(lines) if ln.rstrip() == title), None)
    if t_idx is not None:
        w = next((i for i in range(t_idx + 1, len(lines)) if lines[i].strip()), None)
        if w is None or not lines[w].startswith("Written: "):
            at = (w if w is not None else t_idx) + 1
            out.append(V("written", at, "first line after the title does not start `Written: `"))
        else:
            par = []
            k = w
            while k < len(lines) and lines[k].strip() and not lines[k].startswith("#"):
                par.append(lines[k].strip())
                k += 1
            out.extend(_written_violations(" ".join(par), w + 1, s))

    plans = _section(free, "## Active plans")
    pv, body = _table_violations(plans, s.plans_header, "Active plans")
    out.extend(pv)
    if "## Active plans" in names and "open step" in s.plans_header:
        idx = s.plans_header.index("open step")
        rx = _step_regex(s)
        for n, c in body:
            if not rx.fullmatch(c[idx]):
                out.append(V("open step", n, f"open step {c[idx]!r} matches none of the README's forms"))

    assess = _section(free, "## Active assessments")
    non_blank = [(n, ln) for n, ln in assess if ln.strip()]
    if non_blank and non_blank[0][1].lstrip().startswith("|"):
        av, _ = _table_violations(assess, s.assess_header, "Active assessments")
        out.extend(av)
    elif "## Active assessments" in names and [ln for _, ln in non_blank] != ["None."]:
        at = non_blank[0][0] if non_blank else 1
        out.append(V("tables", at, "Active assessments is neither `None.` nor the table"))

    if s.max_lines is not None and len(lines) > s.max_lines:
        out.append(V("length", s.max_lines + 1, f"{len(lines)} lines against At most {s.max_lines}"))
    if s.max_width is not None:
        for n, ln in enumerate(lines, 1):
            if not ln.lstrip().startswith("|") and len(ln) > s.max_width:
                out.append(V("width", n, f"{len(ln)} characters against at most {s.max_width}"))
    return out


# ---------------------------------------------------------------- live files


@pytest.fixture(scope="module")
def schema():
    return parse_schema(
        README.read_text(encoding="utf-8"),
        PLAN_TEMPLATE.read_text(encoding="utf-8"),
        CHECKPOINT.read_text(encoding="utf-8"),
    )


@pytest.fixture(scope="module")
def live():
    return SESSION.read_text(encoding="utf-8")


def _only(vs, *tags):
    return [str(v) for v in vs if v.tag in tags]


def test_p0_sources_are_all_found(schema):
    """An empty parse of README, the plan template or the Occasions table would let every other
    check pass on nothing; each missing source must fail by name."""
    assert schema.problems == []


def test_p1_title_and_headings(schema, live):
    """SESSION.md left the heading list and order the README's schema block states."""
    assert _only(violations(live, schema), "title", "headings") == []


def test_p2_written_line(schema, live):
    """The Written line left its one-sentence form: timestamp, seat, a listed Reason."""
    assert _only(violations(live, schema), "written") == []


def test_p3_tables(schema, live):
    """An Active plans or Active assessments table left the columns the README's block states."""
    assert _only(violations(live, schema), "tables") == []


def test_p4_open_steps(schema, live):
    """An open step is in none of the forms the README lists, so a resume reads the wrong altitude."""
    assert _only(violations(live, schema), "open step") == []


def test_p4_literals_pinned_to_readme(schema):
    """The open-step grammar here is a copy of the README's prose list; a README rename of a
    state word must fail here rather than leave the copy silently stale."""
    assert literal_problems(schema) == []


def test_p5_length(schema, live):
    """SESSION.md is longer than the README's stated limit, so resuming stops being flat."""
    assert _only(violations(live, schema), "length") == []


def test_p5_width(schema, live):
    """A line outside a table is wider than the README's stated limit and will not fit one screen."""
    assert _only(violations(live, schema), "width") == []


def test_p6_occasions_are_reasons(schema):
    """A checkpoint occasion has no Reason value in the README's list, so its Written line
    could not pass the check."""
    assert occasion_problems(schema) == []


def test_live_session_record_has_no_violations(schema, live):
    """The sum of every predicate, with each failure naming SESSION.md and its line."""
    assert [str(v) for v in violations(live, schema)] == []


# ------------------------------------------------------------- in-memory cases

GOOD_WRITTEN = "Written: 2026-10-27 07:08 EDT by architecture-strategist. Reason: agent deployed (checks)."
GOOD_STEP = "m02s06 — kickoff owed; planner running"


def _row(cells):
    return "| " + " | ".join(cells) + " |"


def _sep(n):
    return "|" + ":--|" * n


def build(s, written=GOOD_WRITTEN, step=GOOD_STEP, assess_rows=None, order=None):
    heads = order or s.headings[1:]
    out = [s.headings[0], "", written, ""]
    for head in heads:
        out.append(head)
        if head == "## Active plans":
            cells = ["x"] * len(s.plans_header)
            cells[s.plans_header.index("open step")] = step
            out += [_row(s.plans_header), _sep(len(s.plans_header)), _row(cells), "",
                    "Resume one with `/resume-plan <topic>`."]
        elif head == "## Active assessments":
            if assess_rows is None:
                out.append("None.")
            else:
                out += [_row(s.assess_header), _sep(len(s.assess_header))]
                out += [_row(["y"] * len(s.assess_header)) for _ in range(assess_rows)]
        else:
            out.append("Line.")
        out.append("")
    return "\n".join(out[:-1]) + "\n"


def sub(old, new, count=1):
    def f(t):
        assert old in t, f"anchor {old!r} not in the built text"
        return t.replace(old, new, count)
    return f


def _check(s, text, tag, needle):
    got = [v for v in violations(text, s) if v.tag == tag]
    assert got, f"no {tag} violation raised"
    assert any(needle in v.msg for v in got), [str(v) for v in got]
    assert all(str(v).startswith(SESSION_REL + ":") for v in got)


def test_built_text_is_valid(schema):
    """The base for every case below must itself pass, or each case would fail for the base's
    fault and prove nothing about its clause."""
    assert violations(build(schema), schema) == []
    assert violations(build(schema, assess_rows=2), schema) == []


HEADING_CASES = [
    ("M1 missing", sub("## Deadline watch\n", ""), "headings", "## Deadline watch"),
    ("M3 extra", sub("## Deadline watch", "## Notes\nx\n\n## Deadline watch"), "headings", "unexpected heading `## Notes`"),
    ("M4 case", sub("## Repo", "## repo"), "headings", "`## repo` against `## Repo`"),
    ("M5 title", lambda t: "stray line\n" + t, "title", "line 1 is not"),
]


@pytest.mark.parametrize("name,fn,tag,needle", HEADING_CASES, ids=[c[0] for c in HEADING_CASES])
def test_heading_clauses(schema, name, fn, tag, needle):
    """Each heading clause (present, exact text, no extras, title first) fails on its own."""
    _check(schema, fn(build(schema)), tag, needle)


def test_heading_order(schema):
    """Two sections swapped is the same set of headings in the wrong order."""
    h = schema.headings[1:]
    i, j = h.index("## Active plans"), h.index("## Active assessments")
    h[i], h[j] = h[j], h[i]
    _check(schema, build(schema, order=h), "headings", "order differs at `## Active plans`")


WRITTEN_CASES = [
    ("M6a position", sub("\nWritten:", "\nNote.\n\nWritten:"), "first line after the title does not start"),
    ("M6b timestamp", sub("07:08", "7:08"), "timestamp form"),
    ("M6c seat", sub(" by architecture-strategist", ""), "no `by <seat>`"),
    ("M6d reason label", sub("Reason:", "Because:"), "no `Reason:`"),
    ("M6e unlisted", sub("agent deployed", "agent sent"), "reason `agent sent` not in"),
    ("M6f prefix", sub("agent deployed (checks)", "escalation rul (checks)"), "reason `escalation rul` not in"),
    ("M6f glued", sub("agent deployed (checks)", "escalationruled (checks)"), "reason `escalationruled` not in"),
    ("M6g second sentence", sub("(checks).", "(checks). Before it: slice close (x)."), "text after the reason's parenthetical"),
    ("M6h unclosed", sub("(checks)", "(checks"), "unbalanced parenthetical"),
    ("M6g nested close", sub("(checks).", "(a (b)) tail (c)."), "text after the reason's parenthetical"),
    ("M6g bare tail", sub(" (checks).", ". Extra."), "text after the reason, expected"),
]


@pytest.mark.parametrize("name,fn,needle", WRITTEN_CASES, ids=[c[0] for c in WRITTEN_CASES])
def test_written_clauses(schema, name, fn, needle):
    """Each Written clause fails on its own: position, timestamp, seat, label, listed value,
    the boundary after the value, one sentence, a closed parenthetical."""
    _check(schema, fn(build(schema)), "written", needle)


@pytest.mark.parametrize(
    "reason_text",
    [
        "escalation ruled.",
        "escalation ruled (the ruling is in the kickoff).",
        "escalation.",
        "row write (a (nested) note).",
        "plan close.",
    ],
)
def test_written_accepts_listed_reasons(schema, reason_text):
    """The new value `escalation ruled` and a balanced nested parenthetical must pass, or the
    schema rejects the line the after-ruling checkpoint writes. `escalation` still passes too,
    so the longer value is matched first and the shorter is not read as its prefix."""
    written = "Written: 2026-10-27 07:08 EDT by architecture-strategist. Reason: " + reason_text
    assert _only(violations(build(schema, written=written), schema), "written") == []


def test_written_wrapped_paragraph_joins(schema):
    """The line wraps in the file; the paragraph, not the physical line, is the sentence."""
    written = ("Written: 2026-10-27 07:08 EDT by architecture-strategist, session `x`. Reason:\n"
               "agent deployed (checks).")
    assert _only(violations(build(schema, written=written), schema), "written") == []


def test_written_reason_new_value_comes_from_readme(schema):
    """A reason value is accepted only because the README's block lists it: with it removed from
    the list the same line fails."""
    written = "Written: 2026-10-27 07:08 EDT by architecture-strategist. Reason: escalation ruled."
    text = build(schema, written=written)
    assert _only(violations(text, schema), "written") == []
    trimmed = Schema(**{**schema.__dict__, "reasons": [r for r in schema.reasons if r != "escalation ruled"]})
    _check(trimmed, text, "written", "reason `escalation ruled` not in")


def test_table_header_column_dropped(schema):
    """M7a: a column missing from the header (and the row) is a different table."""
    text = build(schema)
    lines = text.splitlines()
    i = next(n for n, ln in enumerate(lines) if ln.startswith("| " + schema.plans_header[0]))
    lines[i] = _row(schema.plans_header[:1] + schema.plans_header[2:])
    lines[i + 2] = _row(["x"] * (len(schema.plans_header) - 1))
    _check(schema, "\n".join(lines) + "\n", "tables", "Active plans header")


def test_table_separator_width(schema):
    """M7b: a separator with fewer cells than the header is a broken table."""
    text = build(schema)
    sep = _sep(len(schema.plans_header))
    assert sep in text
    _check(schema, text.replace(sep, sep.replace(":--|", "", 1)), "tables",
           f"separator has {len(schema.plans_header) - 1} cells")


def test_table_row_width(schema):
    """M7c: a body row with a cell missing."""
    text = build(schema)
    cells = ["x"] * len(schema.plans_header)
    cells[schema.plans_header.index("open step")] = GOOD_STEP
    full = _row(cells)
    assert full in text
    short = _row(cells[:-1])
    _check(schema, text.replace(full, short), "tables", f"has {len(schema.plans_header) - 1} cells")


def test_table_header_line_deleted(schema):
    """M7d: with the header deleted the separator would be read as the header; it must still fail."""
    text = build(schema)
    head = _row(schema.plans_header) + "\n"
    assert head in text
    _check(schema, text.replace(head, ""), "tables", "Active plans header")


def test_assessments_none_exact(schema):
    """M7e: `None` without the full stop is not the stated empty form."""
    _check(schema, build(schema).replace("None.\n", "None\n"), "tables", "neither `None.` nor the table")


def test_assessments_header(schema):
    """M7f: a filled assessments table is held to the README's header, not only the plans one."""
    text = build(schema, assess_rows=1)
    head = _row(schema.assess_header)
    assert head in text
    bad = _row([c for c in schema.assess_header if c != "direction status"])
    _check(schema, text.replace(head, bad), "tables", "Active assessments header")


def test_no_active_plans_table(schema):
    """A section with no table at all is not an empty table."""
    text = build(schema)
    kept = [ln for ln in text.splitlines() if not ln.startswith("|")]
    _check(schema, "\n".join(kept) + "\n", "tables", "no Active plans table")


GOOD_STEPS = [
    "plan drafted", "plan sent back", "m02plan owed", "m02plan drafted", "m02plan sent back",
    "m02s06 — kickoff owed", "m02s06 — go owed", "m02s06 — kickoff written",
    "m02s06 — adjudicated", "m02s06 — adjudicated; coder running",
    "m02s06 — coder returned", "m02s06 — review returned; reviewer running",
    "m02s06 — go recorded", "m02s06 — fix round 1, coder returned",
    "m02s06 — kickoff owed; planner running", "m02 — review owed", "m02 — review returned",
    "m02 — awaiting the owner's close", "step03 — in the plan's words",
    "m01s03 — kickoff owed; research-reviewer running",
]
BAD_STEPS = [
    ("M8a split token", "m02 s06 — kickoff owed; planner running"),
    ("M8b phase not listed", "m02s06 — kickoff; planner running"),
    ("M8c hyphen for dash", "m02s06 - kickoff owed"),
    ("M8d no comma", "m02s06 — fix round 1 coder returned"),
    ("M8e role without running", "m02s06 — kickoff owed; planner"),
    ("M8f mNN state", "m02 — close review running"),
    ("M8g mNNplan state", "m03plan pending"),
    ("M8h plan state", "plan approved"),
    ("M8i stepNN without state", "step03"),
    ("M8j closed is never open", "m02s06 — closed"),
    ("empty", ""),
    ("upper-case role", "m02s06 — kickoff owed; Planner running"),
]


@pytest.mark.parametrize("step", GOOD_STEPS)
def test_open_step_forms_accepted(schema, step):
    """A form the README lists is rejected, so a checkpoint writing it would turn the suite red."""
    assert _only(violations(build(schema, step=step), schema), "open step") == []


@pytest.mark.parametrize("name,step", BAD_STEPS, ids=[c[0] for c in BAD_STEPS])
def test_open_step_forms_rejected(schema, name, step):
    """A form outside the README's list passes, so a resume would read the wrong altitude."""
    _check(schema, build(schema, step=step), "open step", "matches none of the README's forms")


def test_length_limit_exact(schema):
    """M9: exactly the stated number passes and one over fails."""
    lines = build(schema).splitlines()
    pad = schema.max_lines - len(lines)
    assert pad >= 0
    exact = "\n".join(lines + ["Line."] * pad) + "\n"
    assert len(exact.splitlines()) == schema.max_lines
    assert _only(violations(exact, schema), "length") == []
    _check(schema, exact + "Line.\n", "length", f"{schema.max_lines + 1} lines against At most {schema.max_lines}")


def test_width_limit_exact(schema):
    """The width limit: a non-table line of exactly the limit passes, one character more fails,
    and a table row of any width passes (a row cannot be wrapped)."""
    base = build(schema)
    at = "x" * schema.max_width
    assert _only(violations(sub("Line.", at)(base), schema), "width") == []
    _check(schema, sub("Line.", at + "x")(base), "width", f"{schema.max_width + 1} characters")
    wide_row = sub("| x | x |", "| " + "w" * (schema.max_width + 20) + " | x |")(base)
    assert _only(violations(wide_row, schema), "width") == []


def test_width_applies_to_wrapped_written_lines(schema):
    """The Written paragraph is outside a table, so each of its physical lines is held to the limit."""
    long = "Written: 2026-10-27 07:08 EDT by architecture-strategist, session " + "z" * schema.max_width + ". Reason: on demand."
    _check(schema, build(schema, written=long), "width", "characters against at most")


# Sources: each stated value is read from its one place.

README_TEXT = README.read_text(encoding="utf-8")
TEMPLATE_TEXT = PLAN_TEMPLATE.read_text(encoding="utf-8")
CHECKPOINT_TEXT = CHECKPOINT.read_text(encoding="utf-8")


def _parse(readme=None, template=None, checkpoint=None):
    return parse_schema(readme or README_TEXT, template or TEMPLATE_TEXT, checkpoint or CHECKPOINT_TEXT)


def _swap(text, old, new):
    assert old in text, f"anchor {old!r} missing"
    return text.replace(old, new, 1)


def test_headings_follow_the_readme_fence(schema):
    """M10: renaming a heading in the README's block changes what is expected, so SESSION.md fails
    against the README and not against a copy held here."""
    s = _parse(readme=_swap(README_TEXT, "\n## Repo\n", "\n## Repository\n"))
    _check(s, build(schema), "headings", "`## Repo` against `## Repository`")


def test_reasons_follow_the_readme_fence(schema):
    """M11: a reason removed from the README's list is rejected in SESSION.md."""
    s = _parse(readme=_swap(README_TEXT, " | agent deployed", ""))
    assert "agent deployed" not in s.reasons
    _check(s, build(schema), "written", "reason `agent deployed` not in")


def test_plans_header_follows_the_readme_fence(schema):
    """M12: the Active plans header is read from the README's block."""
    s = _parse(readme=_swap(README_TEXT, "| open step | next action |", "| open step | next step |"))
    _check(s, build(schema), "tables", "Active plans header")


def test_phases_follow_the_template(schema):
    """M13: a phase renamed in the plan template is rejected in SESSION.md's open step."""
    s = _parse(template=_swap(TEMPLATE_TEXT, "kickoff written", "kickoff done"))
    _check(s, build(schema, step="m02s06 — kickoff written"), "open step", "matches none")


def test_literal_renamed_in_readme_is_caught(schema):
    """M14: a state word renamed in the README fails the pin on the grammar's copy."""
    s = _parse(readme=_swap(README_TEXT, "`review owed`", "`review pending`"))
    assert any("`review owed`" in p for p in literal_problems(s))


def test_length_follows_the_readme(schema):
    """M15: the limit is the README's number, not one held here."""
    s = _parse(readme=_swap(README_TEXT, "At most 40 lines", "At most 10 lines"))
    assert s.max_lines == 10
    _check(s, build(schema) + "Line.\n" * 10, "length", "against At most 10")


def test_width_follows_the_readme(schema):
    """The width is the README's number, not one held here."""
    s = _parse(readme=_swap(README_TEXT, "longer than 100 characters", "longer than 20 characters"))
    assert s.max_width == 20
    _check(s, build(schema), "width", "against at most 20")


def test_source_loss_is_reported(schema):
    """M16: each missing source fails by name rather than parsing to an empty schema that passes."""
    stated = _swap(README_TEXT, "At most 40 lines", "At most forty lines")
    assert any("no stated length" in p for p in _parse(readme=stated).problems)
    width = _swap(README_TEXT, "longer than 100 characters", "wider than a hundred")
    assert any("no stated width" in p for p in _parse(readme=width).problems)
    reason = _swap(README_TEXT, "Reason: <slice close", "Why: <slice close")
    assert any("no Reason list" in p for p in _parse(readme=reason).problems)
    chain = _swap(TEMPLATE_TEXT, "phases are:", "stages are:")
    assert any("phase chains found 1, expected 2" in p for p in _parse(template=chain).problems)
    fence_at = README_TEXT.index("```\n# Session record")
    nofence = README_TEXT[:fence_at] + README_TEXT[fence_at + 4:]
    assert any("no schema block" in p for p in _parse(readme=nofence).problems)
    assert any("no occasion rows" in p for p in _parse(checkpoint="## Occasions\n\nnone\n").problems)
    assert any("no section" in p for p in _parse(readme="# nothing\n").problems)


def test_occasion_not_a_reason_is_caught(schema):
    """M17: an occasion the README gives no Reason value for fails, from the checkpoint side."""
    s = _parse(checkpoint=_swap(CHECKPOINT_TEXT, "| `on demand` |", "| `on request` |"))
    assert any("`on request`" in p for p in occasion_problems(s))


# Second source: `/close-plan`'s occasions, held to the same README list.

CLOSE_PLAN_TEXT = CLOSE_PLAN.read_text(encoding="utf-8")


def test_p6b_close_plan_occasions_are_reasons(schema):
    """A `/close-plan` occasion has no Reason value in the README's list, so the Written line that
    ending writes could not pass the check. Its table must also be found: an empty parse passes."""
    assert close_plan_problems(schema, CLOSE_PLAN_TEXT) == []


def test_p6c_occasions_belong_to_one_command(schema):
    """An occasion in both tables gives one Reason value to two commands, so a Written line no
    longer says which ran; and a test pointed at the wrong file would read the same rows twice."""
    assert shared_occasion_problems(schema, CLOSE_PLAN_TEXT) == []


def test_occasion_rows_read_only_the_occasions_table():
    """M18: only rows under `## Occasions` whose first cell is backticked are occasions. A header
    row, an unbackticked cell, or a row under another heading counted here would put a word on
    the list that no command runs."""
    text = ("## Before\n| `early` | x |\n\n## Occasions\n\n| Occasion | Run when |\n|:--|:--|\n"
            "| `plan close` | x |\n| plain | x |\n\n## After\n| `late` | x |\n")
    assert occasion_rows(text) == ["plan close"]


def test_close_plan_source_loss_is_reported(schema):
    """M19: a `/close-plan` file with no occasion rows fails by name rather than passing on nothing."""
    got = close_plan_problems(schema, "## Occasions\n\nnone\n")
    assert any("close-plan.md" in p and "no occasion rows" in p for p in got), got


def test_close_plan_occasion_not_a_reason_is_caught(schema):
    """M20: an occasion the README gives no Reason value for fails, from the `/close-plan` side."""
    text = _swap(CLOSE_PLAN_TEXT, "| `plan drop` |", "| `plan dropped` |")
    assert any("`plan dropped`" in p for p in close_plan_problems(schema, text))


def test_close_plan_occasion_follows_the_readme_reasons(schema):
    """M21: a `/close-plan` occasion is accepted only because the README lists it: with the value
    removed from the README's list the same table fails."""
    s = _parse(readme=_swap(README_TEXT, " | plan abandon", ""))
    assert "plan abandon" not in s.reasons
    assert any("`plan abandon`" in p for p in close_plan_problems(s, CLOSE_PLAN_TEXT))


def test_checkpoint_occasion_follows_the_readme_reasons(schema):
    """M22: the same from the README side for `/checkpoint`: a value removed from the README's list
    fails the checkpoint table, not only a Written line that uses it."""
    s = _parse(readme=_swap(README_TEXT, " | on demand", ""))
    assert any("`on demand`" in p for p in occasion_problems(s))


def test_shared_occasion_is_caught(schema):
    """M23: an ending put back in `/checkpoint`'s table is caught as an occasion of two commands."""
    row = "| `on demand` |"
    s = _parse(checkpoint=_swap(CHECKPOINT_TEXT, row, "| `plan close` | x | x | x |\n" + row))
    assert any("`plan close`" in p for p in shared_occasion_problems(s, CLOSE_PLAN_TEXT))


@pytest.mark.parametrize("reason_text", ["plan drop.", "plan abandon (before its root index)."])
def test_written_accepts_ending_reasons(schema, reason_text):
    """The two new endings' values must pass the Written check, or the line `/close-plan` writes
    at a drop or an abandonment turns the suite red at its first run."""
    written = "Written: 2026-10-27 07:08 EDT by architecture-strategist. Reason: " + reason_text
    assert _only(violations(build(schema, written=written), schema), "written") == []
