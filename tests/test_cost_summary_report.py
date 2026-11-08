"""cost_summary summary: per-step spend from the log, and no gap passes silently.

The guard under test is that every figure the summary prints is priced by the rates
table or the run raises: a window cut from the wrong log line, a model, modifier,
class or tier the table cannot price, or a charge Claude Code made that the tally
cannot see must never become a plausible total. Every transcript plants CANARY in
message content and asserts it is absent from returned text, stdout and stderr.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / ".ai-context" / "tools" / "cost-summary" / "cost_summary.py"
CANARY = "CANARY content 7f3a"
CANARY_TOKEN = "CANARYtoken7f3a"
A = "11111111-2222-3333-4444-555555555555"
B = "22222222-2222-3333-4444-555555555555"
C = "33333333-2222-3333-4444-555555555555"
D = "44444444-2222-3333-4444-555555555555"
E = "55555555-2222-3333-4444-555555555555"
TODAY = date(2026, 10, 10)
DAY = "2026-10-05"
HOST = "HOST1"
SRC = "https://example.invalid/pricing"


def _load():
    spec = importlib.util.spec_from_file_location("cost_summary_report_under_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolves annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def cs(capsys):
    mod = _load()
    yield mod
    out, err = capsys.readouterr()
    assert CANARY not in out, out
    assert CANARY not in err, err


def at(hms):
    return f"{DAY}T{hms}+00:00"


def dt(hms):
    return datetime.fromisoformat(at(hms))


def ms(hms):
    return int(dt(hms).timestamp() * 1000)


def log_line(hms, event, step, sid="-"):
    return f"{at(hms)} {event} {step} {sid} {HOST}"


def write_lines(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n",
                    encoding="utf-8")


def rec(mid, hms, model="claude-a", inp=0, out=0, stop="end_turn", speed="standard", w1=0):
    """w1 > 0 with every top-level count zero is the measured split-only shape."""
    usage = {
        "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": w1},
        "speed": speed, "inference_geo": "global",
    }
    return {"type": "assistant", "timestamp": at(hms), "uuid": "u-" + mid,
            "message": {"id": mid, "model": model, "stop_reason": stop,
                        "content": [{"type": "text", "text": CANARY}], "usage": usage}}


def cost_state(sid, start_hms, models, unknown=False):
    return {"type": "cost-state", "sessionId": sid, "startTime": ms(start_hms),
            "hasUnknownModelCost": unknown,
            "modelUsage": {m: {"inputTokens": 0, "outputTokens": 0, "cacheReadInputTokens": 0,
                               "cacheCreationInputTokens": 0, "webSearchRequests": web,
                               "costUSD": cost} for m, (cost, web) in models.items()}}


def main_file(root, sid, lines):
    write_lines(root / "proj" / f"{sid}.jsonl", lines)


def sub_file(root, sid, name, agent_type, lines):
    base = root / "proj" / sid / "subagents"
    write_lines(base / f"agent-{name}.jsonl", lines)
    (base / f"agent-{name}.meta.json").write_text(json.dumps({"agentType": agent_type}),
                                                  encoding="utf-8")


def flat(i, o, cr, w5, w1):
    return {"input": i, "output": o, "cache_read": cr, "cache_write_5m": w5, "cache_write_1h": w1}


@pytest.fixture
def rates_file(tmp_path):
    """Fixture rates: claude-a flat, claude-t tiered at 100000, claude-nc flat with no 1h rate."""
    entries = {
        "claude-a": {"as_of": "2026-10-01", "source": SRC, "usd_per_mtok": {
            "input": "1.00", "output": "2.00", "cache_read": "0.10",
            "cache_write_5m": "1.25", "cache_write_1h": "2.00"}},
        "claude-t": {"as_of": "2026-10-01", "source": SRC, "tiers": [
            {"max_prompt_tokens": 100000, "usd_per_mtok": {
                "input": "0.10", "output": "0.50", "cache_read": "0.01",
                "cache_write_5m": "0.125", "cache_write_1h": "0.20"}},
            {"max_prompt_tokens": None, "usd_per_mtok": {
                "input": "0.50", "output": "2.50", "cache_read": "0.05",
                "cache_write_5m": "0.625", "cache_write_1h": "1.00"}}]},
        "claude-nc": {"as_of": "2026-10-01", "source": SRC, "usd_per_mtok": {
            "input": "1.00", "output": "2.00", "cache_read": "0.10", "cache_write_5m": "1.25"}},
    }
    p = tmp_path / "rates.json"
    p.write_text(json.dumps({"schema": 1, "models": entries}), encoding="utf-8")
    return p


@pytest.fixture
def rates(cs, rates_file):
    return cs.load_rates(rates_file)


def topic(tmp_path, lines):
    d = tmp_path / "tasks" / "x"
    write_lines(d / "_ai_session_id.log", lines)
    return d


def test_windows_come_from_close_lines_in_time_order(cs, tmp_path):
    """Breaks if windows are taken in file order, open anywhere but the earliest line and the
    previous close, or if a session line ends a window."""
    d = topic(tmp_path, [log_line("10:00:00", "close", "plan"),
                         log_line("09:00:00", "session", "plan", A),
                         log_line("10:30:00", "session", "backfill", B),
                         log_line("12:00:00", "close", "step05")])
    got = cs.windows(cs.parse_log(d / "_ai_session_id.log"))
    assert got == [("plan", dt("09:00:00"), dt("10:00:00")),
                   ("step05", dt("10:00:00"), dt("12:00:00"))], got


@pytest.mark.parametrize("name,bad,n", [
    ("fields", f"{at('10:00:00')} session plan {A} {HOST} {CANARY}", 2),
    ("event", f"{at('10:00:00')} sesion {CANARY_TOKEN} {A} {HOST}", 2),
    ("naive", f"{DAY}T10:00:00 session {CANARY_TOKEN} {A} {HOST}", 2),
    ("duplicate", log_line("11:00:00", "close", "step05"), 3),
])
def test_malformed_log_line_names_the_line_not_its_text(cs, tmp_path, name, bad, n):
    """Breaks if a malformed log line is accepted (a window or session silently lost) or its
    text, which can carry anything pasted into the log, is echoed."""
    lines = [log_line("09:00:00", "session", "plan", A)]
    if name == "duplicate":
        lines.append(log_line("10:00:00", "close", "step05"))
    lines.append(bad)
    d = topic(tmp_path, lines)
    with pytest.raises(cs.ToolError) as e:
        cs.parse_log(d / "_ai_session_id.log")
    assert f"log line {n}" in str(e.value), str(e.value)
    assert CANARY not in str(e.value) and CANARY_TOKEN not in str(e.value), str(e.value)


def test_second_close_assess_is_its_own_window(cs, tmp_path, rates):
    """Breaks if a re-assessed topic exits 2, or if the second assessment's spend merges into
    another window or vanishes."""
    root = tmp_path / "projects"
    root.mkdir()
    d = topic(tmp_path, [log_line("09:00:00", "session", "assess", A),
                         log_line("10:00:00", "close", "assess"),
                         log_line("11:00:00", "session", "assess", A),
                         log_line("12:00:00", "close", "assess"),
                         log_line("13:00:00", "close", "plan")])
    got = cs.windows(cs.parse_log(d / "_ai_session_id.log"))
    assert got == [("assess", dt("09:00:00"), dt("10:00:00")),
                   ("assess", dt("10:00:00"), dt("12:00:00")),
                   ("plan", dt("12:00:00"), dt("13:00:00"))], got
    rows = cs.summary(d, root, rates, TODAY).splitlines()
    assert rows.count("| assess | - | - | 0.00 |") == 2, rows
    assert rows.count("| plan | - | - | 0.00 |") == 1, rows


@pytest.mark.parametrize("step", ["plan", "m01plan", "m01s02", "m01"])
def test_second_close_of_any_other_step_still_raises(cs, tmp_path, step):
    """Breaks if the assess exemption leaks to a slice, milestone or plan step, where a second
    close still raises."""
    d = topic(tmp_path, [log_line("09:00:00", "session", step, A),
                         log_line("10:00:00", "close", step),
                         log_line("11:00:00", "close", step)])
    with pytest.raises(cs.ToolError) as e:
        cs.parse_log(d / "_ai_session_id.log")
    assert "log line 3" in str(e.value), str(e.value)


def test_m01_step_names_are_window_labels_unchanged(cs, tmp_path, rates):
    """Breaks if M1's step names stop reaching the summary as written (a digit-stripping or
    prefix rule in the label)."""
    root = tmp_path / "projects"
    root.mkdir()
    d = topic(tmp_path, [log_line("09:00:00", "session", "m01plan", A),
                         log_line("10:00:00", "close", "m01plan"),
                         log_line("11:00:00", "close", "m01s02"),
                         log_line("12:00:00", "close", "m01")])
    assert [w[0] for w in cs.windows(cs.parse_log(d / "_ai_session_id.log"))] == [
        "m01plan", "m01s02", "m01"]
    rows = cs.summary(d, root, rates, TODAY).splitlines()
    for row in ("| m01plan | - | - | 0.00 |", "| m01s02 | - | - | 0.00 |", "| m01 | - | - | 0.00 |"):
        assert row in rows, (row, rows)


def test_limits_counts_split_only_replies_across_the_topics_sessions(cs, tmp_path, rates):
    """Breaks if tokens priced by assumption go uncounted, are counted per
    window and miss one priced elsewhere, or a duplicate copy counts twice."""
    root = tmp_path / "projects"
    d = topic(tmp_path, [log_line("09:00:00", "session", "plan", A),
                         log_line("12:00:00", "close", "plan")])
    main_file(root, A, [rec("z1", "10:00:00", w1=500_000) for _ in range(3)]
              + [rec("z2", "13:00:00", w1=500_000)])
    got = cs.summary(d, root, rates, TODAY).splitlines()
    assert "| plan | main | claude-a | 1.00 |" in got, got
    assert ("- Replies whose top-level token counts are all zero but whose 5m/1h cache-write split "
            "is not, in this topic's sessions: 2 (1000000 cache-write tokens, priced from the "
            "split as recorded; their output is undercounted).") in got, got


def test_summary_pins_the_per_step_role_model_table(cs, tmp_path, rates):
    """Breaks if spend lands in the wrong step, role, model or tier; if a record outside every
    window is counted; if a zero-token <synthetic> record raises; or if the label or the
    partial count is lost."""
    root = tmp_path / "projects"
    d = topic(tmp_path, [log_line("09:00:00", "session", "plan", A),
                         log_line("10:00:00", "close", "plan"),
                         log_line("10:30:00", "session", "backfill", B),
                         log_line("12:00:00", "close", "step05")])
    main_file(root, A, [
        rec("a1", "08:30:00", inp=1_000_000),
        rec("a2", "09:30:00", inp=1_000_000),
        rec("a3", "09:45:00", model="<synthetic>"),
        rec("a4", "09:50:00", out=500_000, stop=None),
        rec("a5", "10:00:00", out=1_000_000),
        rec("a6", "12:30:00", inp=1_000_000),
    ])
    sub_file(root, A, "c", "coder", [
        rec("s1", "11:00:00", model="claude-t", inp=100_000),
        rec("s2", "11:10:00", model="claude-t", inp=200_000),
        rec("s3", "11:20:00", inp=1_000_000),
    ])
    main_file(root, B, [rec("b1", "11:30:00", model="claude-t", inp=100_000)])
    text = cs.summary(d, root, rates, TODAY)
    assert CANARY not in text
    got = text.splitlines()
    for row in ("| plan | main | claude-a | 2.00 |",
                "| step05 | main | claude-a | 2.00 |",
                "| step05 | main | claude-t | 0.01 |",
                "| step05 | subagent:coder | claude-a | 1.00 |",
                "| step05 | subagent:coder | claude-t | 0.11 |",
                "| total | | | 5.12 |",
                "estimate (API list price), not actual cost. Rates as of 2026-10-01.",
                "- Replies with no complete copy: 1 (their output is undercounted)."):
        assert row in got, (row, text)
    assert got[-1] == ("Estimated cost (API list price, rates as of 2026-10-01): $5.12; steps 2, "
                       "sessions 2. Claude Code's own figure: $0.00 against a tally of $0.00 "
                       "on 0 of 2 sessions."), got[-1]


def _by_cell(model, tier, classes, speed="standard"):
    return {"by_cell": {"main": {model: {speed: {"global": {tier: classes}}}}}}


@pytest.mark.parametrize("name,model,tier,speed,kind", [
    ("model", "zz-canary-model", "all", "standard", "unknown model"),
    ("class", "claude-nc", "all", "standard", "class without a rate"),
    ("modifier", "claude-a", "all", "fast", "modifier"),
    ("tier", "claude-t", "all", "standard", "tier"),
])
def test_require_priced_names_the_gap_kind_not_the_value(cs, rates, name, model, tier, speed, kind):
    """Breaks if a table gap yields a partial total instead of an error, or the error echoes a
    model id or modifier value."""
    classes = flat(1000, 0, 0, 0, 1000 if name == "class" else 0)
    est = cs.price(_by_cell(model, tier, classes, speed), rates, TODAY)
    with pytest.raises(cs.ToolError) as e:
        cs.require_priced(est)
    msg = str(e.value)
    assert msg == f"rates table cannot price: {kind}; extend rates.json or the cost tool", msg
    assert "zz-canary-model" not in msg and "fast" not in msg, msg


@pytest.mark.parametrize("name", ["fast_record", "web_search", "unknown_model_cost"])
def test_summary_raises_on_a_gap(cs, tmp_path, rates, name):
    """Breaks if summary prints a figure that omits a charge the tally cannot price: a fast-mode
    record, Claude Code's web search, or a model Claude Code could not price."""
    root = tmp_path / "projects"
    d = topic(tmp_path, [log_line("09:00:00", "session", "plan", A),
                         log_line("12:00:00", "close", "plan")])
    lines = [rec("a1", "10:00:00", inp=1000, speed="fast" if name == "fast_record" else "standard")]
    if name != "fast_record":
        lines.append(cost_state(A, "09:00:00", {"claude-a": (0.01, 1 if name == "web_search" else 0)},
                                unknown=name == "unknown_model_cost"))
    main_file(root, A, lines)
    with pytest.raises(cs.ToolError) as e:
        cs.summary(d, root, rates, TODAY)
    assert CANARY not in str(e.value), str(e.value)


def test_cross_check_prints_claude_code_beside_the_tally_since_start_time(cs, tmp_path, rates):
    """Breaks if the tally side includes usage before Claude Code's startTime, if the Claude Code
    figure drops a side-call model, or if a missing cost-state reads as zero."""
    root = tmp_path / "projects"
    d = topic(tmp_path, [log_line("07:00:00", "session", "plan", C),
                         log_line("07:00:01", "session", "plan", D),
                         log_line("12:00:00", "close", "plan")])
    main_file(root, C, [rec("c1", "08:00:00", inp=1_000_000),
                        rec("c2", "10:00:00", inp=2_000_000),
                        cost_state(C, "09:00:00", {"claude-a": (2.25, 0), "claude-t": (0.05, 0)})])
    main_file(root, D, [rec("d1", "08:00:00", out=1_000_000)])
    got = cs.summary(d, root, rates, TODAY).splitlines()
    assert f"| {C[:8]} | 2.00 | 2.30 | 0.30 |" in got, got
    assert f"| {D[:8]} | 2.00 | none | |" in got, got
    assert "| total | 2.00 | 2.30 | 0.30 |" in got, got
    assert got[-1].endswith("$2.30 against a tally of $2.00 on 1 of 2 sessions."), got[-1]


def test_missing_transcript_marks_incomplete(cs, tmp_path, rates):
    """Breaks if a session with no transcript on this host silently contributes zero and the
    total looks complete."""
    root = tmp_path / "projects"
    root.mkdir()
    d = topic(tmp_path, [log_line("09:00:00", "session", "plan", E),
                         log_line("12:00:00", "close", "plan")])
    got = cs.summary(d, root, rates, TODAY).splitlines()
    assert ", INCOMPLETE" in got[-1], got[-1]
    assert f"- Not found on this host: {E[:8]}" in got, got


@pytest.mark.parametrize("args", [
    ["docs/x"],
    ["tasks/../docs"],
    ["tasks/x/../../docs"],
    ["tasks/x", "--rates", "y"],
])
def test_cli_refuses_bad_topic_and_extra_arguments(cs, tmp_path, monkeypatch, capsys, args):
    """Breaks if the approved command can read or write outside tasks/<kebab-name> or accepts an
    override."""
    calls = []
    monkeypatch.setattr(cs, "summary", lambda *a, **k: calls.append(a) or "")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    before = sorted(tmp_path.rglob("*"))
    rc = cs.main(["summary", *args])
    assert rc == 2
    assert calls == []
    assert sorted(tmp_path.rglob("*")) == before


def test_cli_writes_cost_summary_md_equal_to_stdout(cs, tmp_path, monkeypatch, capsys):
    """Breaks if the file is not written, differs from what was printed, or a step with no spend
    vanishes from the table."""
    projects = tmp_path / "home" / ".claude" / "projects"
    projects.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.chdir(tmp_path)
    d = tmp_path / "tasks" / "x"
    write_lines(d / "_ai_session_id.log", [log_line("09:00:00", "close", "plan")])
    rc = cs.main(["summary", "tasks/x"])
    out, err = capsys.readouterr()
    assert rc == 0, err
    assert (d / "cost-summary.md").read_text(encoding="utf-8") == out
    assert sorted(p.name for p in d.iterdir()) == ["_ai_session_id.log", "cost-summary.md"]
    assert "| plan | - | - | 0.00 |" in out.splitlines(), out
    assert CANARY not in out + err
