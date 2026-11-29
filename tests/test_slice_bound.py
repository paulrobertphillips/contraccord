"""The bound on added slices is the owner's rule, stated once, in loop step 9, and the two plan
templates point at it.

What breaks if this fails: the rule left `.ai-context/loop.md`, moved out of loop step 9, was
stated twice there, or was reworded without this file; or the plan template stopped asking each
milestone for N; or the index template stopped citing the rule in its stopping rule, so a root
index could set a bound of its own again. Rewording the rule means editing `RULE` here, which in
an installed project is a change to a test, and update stops for the owner's approval of it.

What it reads:
* In `.ai-context/loop.md`, the bullet that opens with the rule's bold lead-in, from that line to
  the first line after it that is blank or indented no deeper than the bullet. It must be the only
  such bullet, it must sit inside loop step 9 (from the line opening step 9 to the next numbered
  step or second-level heading), and its words, whitespace joined to single spaces, must equal
  `RULE`.
* In `.ai-context/templates/plan.md`, section "Slices", and in `.ai-context/templates/index.md`,
  section "Recommended stopping rule": the section must hold its pinned line exactly once.

Its limits: it reads words, not meaning; it does not check that no other file restates the rule,
which is the reviewer's read; and it does not read the page, which has no test of its own.

Every rule is shown able to fail by an in-memory case built from the constants and a small fixed
fixture, never from the live files, so a defect in a live file fails only its live test.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LOOP = ".ai-context/loop.md"
PLAN_TEMPLATE = ".ai-context/templates/plan.md"
INDEX_TEMPLATE = ".ai-context/templates/index.md"

LEAD = re.compile(r"^(\s*)- \*\*The bound on added slices\.\*\*")

RULE = (
    "- **The bound on added slices.** Each milestone's `plan.md` states N, its number of planned "
    "slices, and the owner sees N when approving it. N changes only by an amendment to `plan.md` "
    "that the owner approves. Beyond N the milestone may add up to two slices, fix slices and idea "
    "slices together. A fix slice within those two runs without asking, and the milestone-close "
    "report lists it. An idea slice within them still needs the owner's authorisation, because it "
    "changes scope. A third added slice, and each after it, of either kind, is a stop: the "
    "architecture-strategist reports it to the owner with the count and why, at the milestone stop "
    "above for a fix slice and when it proposes an idea slice, and waits. Fix rounds are not "
    "counted; development principle 1 governs them. Nearing the bound never changes a slice's "
    "scope, a review's verdict or whether a fix round runs: work that needs more slices stops and "
    "goes to the owner."
)
N_LINE = "N = <n> planned slices. Slices added beyond N are bounded by loop step 9, \"The bound on added slices\"."
INDEX_LINE = "Cost bound: per milestone, as loop step 9, \"The bound on added slices\" states."


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def loop_problems(text: str) -> list[str]:
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if LEAD.match(line)]
    if len(starts) != 1:
        return [f"{LOOP}: the bound on added slices is stated {len(starts)} times, not once"]
    i = starts[0]
    out: list[str] = []
    step = [k for k, line in enumerate(lines) if line.startswith("9. ")]
    end = next(
        (k for k in range(step[0] + 1, len(lines)) if re.match(r"(\d+\. |## )", lines[k])),
        len(lines),
    ) if step else -1
    if not step or not step[0] < i < end:
        out.append(f"{LOOP}: the bound on added slices is outside loop step 9")
    width = len(LEAD.match(lines[i]).group(1))
    chunk = [lines[i]]
    for nxt in lines[i + 1:]:
        if not nxt.strip() or len(nxt) - len(nxt.lstrip()) <= width:
            break
        chunk.append(nxt)
    if " ".join(" ".join(chunk).split()) != RULE:
        out.append(f"{LOOP}: the bound on added slices does not read as ruled")
    return out


def line_problems(rel: str, text: str, heading: str, pinned: str) -> list[str]:
    lines = text.splitlines()
    section: list[str] = []
    for i, line in enumerate(lines):
        if line == f"## {heading}":
            for nxt in lines[i + 1:]:
                if nxt.startswith("## "):
                    break
                section.append(nxt)
            break
    k = sum(1 for line in section if line.strip() == pinned)
    return [] if k == 1 else [f"{rel}: {heading} holds its pinned line {k} times, not once"]


def test_loop_states_the_bound_as_ruled():
    """Breaks if loop step 9 no longer holds the owner's bound on added slices word for word."""
    assert loop_problems(_read(LOOP)) == []


def test_the_plan_template_asks_for_n():
    """Breaks if a milestone plan written from the template is no longer asked for N."""
    assert line_problems(PLAN_TEMPLATE, _read(PLAN_TEMPLATE), "Slices", N_LINE) == []


def test_the_index_template_cites_the_bound():
    """Breaks if a root index written from the template could set a bound of its own again."""
    assert line_problems(
        INDEX_TEMPLATE, _read(INDEX_TEMPLATE), "Recommended stopping rule", INDEX_LINE
    ) == []


def _swap(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old[:60]
    return text.replace(old, new, 1)


# Fixtures are built from the constants, never from the live files, so a defect in a live file
# fails only the live test above it.
_CUT = RULE.index(" ", 40)
_B = "   " + RULE[:_CUT] + "\n     " + RULE[_CUT + 1:] + "\n"
_LOOP = (
    "## The loop\n\n"
    "8. **Eight.** It\n   ends here.\n"
    "9. **Nine.** It holds:\n" + _B + "   - **Another.** Text.\n\n"
    "## Next\n\nText.\n"
)
_OUT = [f"{LOOP}: the bound on added slices is outside loop step 9"]


@pytest.mark.parametrize("text, expected", [
    pytest.param(_LOOP, [], id="clean"),
    pytest.param(_swap(_LOOP, _B, ""),
                 [f"{LOOP}: the bound on added slices is stated 0 times, not once"], id="deleted"),
    pytest.param(_LOOP + _B,
                 [f"{LOOP}: the bound on added slices is stated 2 times, not once"], id="twice"),
    pytest.param(_swap(_swap(_LOOP, _B, ""), "   ends here.\n", "   ends here.\n" + _B),
                 _OUT, id="in step 8"),
    pytest.param(_swap(_LOOP, _B, "") + _B, _OUT, id="after step 9"),
    pytest.param(_swap(_LOOP, "goes to the owner.\n", "goes to the owner. Or not.\n"),
                 [f"{LOOP}: the bound on added slices does not read as ruled"], id="appended"),
    pytest.param(_swap(_LOOP, "   - **Another.** Text.\n", "     Or not.\n   - **Another.** Text.\n"),
                 [f"{LOOP}: the bound on added slices does not read as ruled"], id="line added"),
])
def test_each_loop_rule_can_fail(text, expected):
    """Breaks if a defect in where or how the bound is stated passes unseen, or a clean one fails."""
    assert loop_problems(text) == expected


_SECTION = "## Slices\n\n{}\n### S1\n\n## Next\n\n{}"


@pytest.mark.parametrize("text, k", [
    pytest.param(_SECTION.format(N_LINE + "\n", ""), 1, id="clean"),
    pytest.param(_SECTION.format("", ""), 0, id="deleted"),
    pytest.param(_SECTION.format("", N_LINE + "\n"), 0, id="moved"),
    pytest.param(_SECTION.format(N_LINE + "\n" + N_LINE + "\n", ""), 2, id="twice"),
])
def test_each_line_rule_can_fail(text, k):
    """Breaks if a section that lost, moved out or doubled its pinned line passes unseen, or a
    clean one fails."""
    expected = [] if k == 1 else [f"x.md: Slices holds its pinned line {k} times, not once"]
    assert line_problems("x.md", text, "Slices", N_LINE) == expected
