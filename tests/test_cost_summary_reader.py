"""cost_summary reader: exact totals, and no transcript content ever printed.

A transcript holds whole conversations. The guard under test is that only
numbers, field names and token-shaped strings leave the tool. Every test plants
CANARY in message content and asserts it is absent from stdout and stderr.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / ".ai-context" / "tools" / "cost-summary" / "cost_summary.py"
CANARY = "CANARY content 7f3a"
SID = "11111111-2222-3333-4444-555555555555"
SID2 = "99999999-2222-3333-4444-555555555555"


def _load():
    spec = importlib.util.spec_from_file_location("cost_summary_under_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolves annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def cs():
    return _load()


def assistant(mid, inp=1, out=1, cr=0, w5=0, w1=0, model="claude-m", stop="end_turn",
              speed="standard", geo="global", cc_total=None, ts="2026-09-17T12:00:00.000Z",
              **usage_over):
    usage = {
        "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
        "cache_creation_input_tokens": w5 + w1 if cc_total is None else cc_total,
        "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1},
        "speed": speed, "inference_geo": geo,
    }
    usage.update(usage_over)
    return {"type": "assistant", "timestamp": ts, "uuid": "u-" + mid,
            "message": {"id": mid, "model": model, "stop_reason": stop,
                        "content": [{"type": "text", "text": CANARY}], "usage": usage}}


def write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n",
                    encoding="utf-8")


def main_file(root, lines, sid=SID, proj="proj-a"):
    write(root / proj / f"{sid}.jsonl", lines)


def sub_file(root, name, lines, meta=None, sid=SID, proj="proj-a"):
    base = root / proj / sid / "subagents"
    write(base / f"agent-{name}.jsonl", lines)
    if meta is not None:
        (base / f"agent-{name}.meta.json").write_text(json.dumps(meta), encoding="utf-8")


def run(cs, capsys, root, *sids):
    rc = cs.main(["tally", "--projects-root", str(root), *sids])
    out, err = capsys.readouterr()
    assert CANARY not in out, out
    assert CANARY not in err, err
    return rc, out, err


def run_ok(cs, capsys, root, *sids):
    rc, out, err = run(cs, capsys, root, *sids)
    assert rc == 0, err
    return json.loads(out)


def test_tally_pins_exact_totals_per_model_and_class(cs, capsys, tmp_path):
    """Breaks if any class is mis-mapped or summed under the wrong model."""
    main_file(tmp_path, [
        assistant("a", inp=10, out=20, cr=30, w5=1, w1=2, model="claude-a"),
        assistant("b", inp=100, out=200, cr=300, w5=0, w1=4, model="claude-a"),
        assistant("c", inp=7, out=8, cr=9, w5=5, w1=6, model="claude-b"),
    ])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["by_model"]["claude-a"] == {"input": 110, "output": 220, "cache_read": 330,
                                         "cache_write_5m": 1, "cache_write_1h": 6}
    assert r["by_model"]["claude-b"] == {"input": 7, "output": 8, "cache_read": 9,
                                         "cache_write_5m": 5, "cache_write_1h": 6}
    assert r["by_class"] == {"input": 117, "output": 228, "cache_read": 339,
                             "cache_write_5m": 6, "cache_write_1h": 12}
    assert r["by_level"] == {"main": r["by_class"]}


def test_subagent_usage_is_attributed_to_its_agent_type(cs, capsys, tmp_path):
    """Breaks if subagent spend lands in main or under the wrong agent type."""
    main_file(tmp_path, [assistant("m", inp=1, out=2)])
    sub_file(tmp_path, "x", [assistant("s1", inp=10, out=20, w5=3)], meta={"agentType": "explore"})
    sub_file(tmp_path, "y", [assistant("s2", inp=100, out=200)], meta={"agentType": "plan"})
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["by_level"]["main"]["input"] == 1
    assert r["by_level"]["subagent:explore"] == {"input": 10, "output": 20, "cache_read": 0,
                                                 "cache_write_5m": 3, "cache_write_1h": 0}
    assert r["by_level"]["subagent:plan"]["input"] == 100
    assert r["by_class"]["input"] == 111


def test_duplicate_entries_count_once(cs, capsys, tmp_path):
    """Breaks if streaming copies double-count (key) or a partial snapshot beats the complete one (last)."""
    m = assistant("m1", inp=100, out=10)
    main_file(tmp_path, [m, m])
    sub_file(tmp_path, "s", [
        assistant("s1", inp=50, out=5, stop=None),
        assistant("s1", inp=50, out=40, stop="end_turn"),
    ], meta={"agentType": "explore"})
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["by_level"]["main"]["input"] == 100, r["by_level"]
    assert r["by_level"]["main"]["output"] == 10, r["by_level"]
    assert r["by_level"]["subagent:explore"]["input"] == 50, r["by_level"]
    assert r["by_level"]["subagent:explore"]["output"] == 40, r["by_level"]
    assert r["partial_messages"] == 0


def test_missing_transcript_is_reported_not_zeroed(cs, capsys, tmp_path):
    """Breaks if an absent session silently contributes zero and the total looks complete."""
    main_file(tmp_path, [assistant("a", inp=5)])
    r = run_ok(cs, capsys, tmp_path, SID, SID2)
    assert r["missing"] == [SID2]
    assert r["incomplete"] is True
    assert r["by_class"]["input"] == 5


def test_ambiguous_transcript_location_is_an_error(cs, capsys, tmp_path):
    """Breaks if one session id found under two projects is resolved by guessing."""
    main_file(tmp_path, [assistant("a")], proj="proj-a")
    main_file(tmp_path, [assistant("a")], proj="proj-b")
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    assert "ambiguous" in err


def test_safe_token_rejects_non_string(cs, capsys):
    """Breaks if a non-string reaches the regex (TypeError) or is echoed."""
    for v in (5, None, ["a"], {"a": 1}, b"abc"):
        assert cs.safe_token(v) == "<non-token>"
    assert CANARY not in capsys.readouterr().out


def test_disallowed_characters_in_model_are_not_printed(cs, capsys, tmp_path):
    """Breaks if a model field containing spaces or other prose is echoed to the output."""
    main_file(tmp_path, [assistant("a", model=f"claude-x {CANARY}")])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert list(r["by_model"]) == ["<non-token>"]


def test_overlong_model_id_is_not_printed(cs, capsys, tmp_path):
    """Breaks if a long string, which may be a pasted blob, is echoed in full."""
    long_id = "a" * 81
    main_file(tmp_path, [assistant("a", model=long_id)])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 0
    assert long_id not in out
    assert "<non-token>" in out
    assert cs.safe_token("a" * 80) == "a" * 80


def test_safe_token_is_anchored(cs, capsys):
    """Breaks if a token-shaped prefix lets the rest of a string through."""
    assert cs.safe_token("claude-x " + CANARY) == "<non-token>"
    assert cs.safe_token("claude-x\n") == "<non-token>"
    assert cs.safe_token("claude-opus-4.1:x_y".replace("_", "-")) == "claude-opus-4.1:x-y"
    assert CANARY not in capsys.readouterr().out


def test_meta_agent_type_passes_through_safe_token(cs, capsys, tmp_path):
    """Breaks if the meta file's agentType is echoed raw into the level label."""
    sub_file(tmp_path, "s", [assistant("s1", inp=3)], meta={"agentType": CANARY})
    main_file(tmp_path, [assistant("m")])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert "subagent:<non-token>" in r["by_level"]


def test_unparseable_line_reports_position_not_content(cs, capsys, tmp_path):
    """Breaks if a decode error echoes the offending line, which is transcript content."""
    main_file(tmp_path, [assistant("a"), "{" + CANARY])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    assert f"{SID}.jsonl line 2" in err
    assert "unparseable" in err


def test_non_integer_usage_reports_type_not_value(cs, capsys, tmp_path):
    """Breaks if the int-check error echoes the offending value."""
    for bad, tname in ((CANARY, "str"), (1.5, "float"), (True, "bool")):
        main_file(tmp_path, [assistant("a", inp=bad)])
        rc, out, err = run(cs, capsys, tmp_path, SID)
        assert rc == 2, bad
        assert "input_tokens" in err
        assert tname in err
        assert "1.5" not in err


def test_internal_error_prints_type_name_only(cs, capsys, tmp_path, monkeypatch):
    """Breaks if the catch-all handler prints str(e), which may hold anything."""
    def boom(*a, **k):
        raise RuntimeError(CANARY)
    monkeypatch.setattr(cs, "tally", boom)
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 3
    assert "RuntimeError" in err


def test_partial_message_is_counted_and_reported(cs, capsys, tmp_path):
    """Breaks if a snapshot with null stop_reason is dropped or absorbed without being flagged."""
    sub_file(tmp_path, "s", [assistant("s1", inp=9, out=4, stop=None)], meta={"agentType": "explore"})
    main_file(tmp_path, [assistant("m")])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["partial_messages"] == 1
    assert r["by_level"]["subagent:explore"]["output"] == 4


def test_ttl_split_mismatch_is_an_error(cs, capsys, tmp_path):
    """Breaks if a shape change in cache_creation silently misprices 5m vs 1h writes."""
    main_file(tmp_path, [assistant("a", w5=10, w1=5, cc_total=20)])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    for field in ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens", "cache_creation_input_tokens"):
        assert field in err
    assert "20" not in err.replace(SID, "")


def _zeroed(mid="z", **over):
    """The measured shape: every top-level count zero, the 5m/1h split intact."""
    kw = dict(inp=0, out=0, cr=0, w5=10, w1=504, cc_total=0, stop="end_turn")
    kw.update(over)
    return assistant(mid, **kw)


def test_all_zero_top_level_record_prices_its_recorded_split(cs, capsys, tmp_path):
    """Breaks if the measured shape (zeroed top-level counts, intact split) stops the run again,
    if the split is dropped, swapped or zeroed, or if a duplicate copy is counted twice."""
    main_file(tmp_path, [_zeroed() for _ in range(5)])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["by_class"]["cache_write_5m"] == 10
    assert r["by_class"]["cache_write_1h"] == 504
    for c in ("input", "output", "cache_read"):
        assert r["by_class"][c] == 0, c
    assert r["split_only_messages"] == 1
    assert r["split_only_tokens"] == 514


@pytest.mark.parametrize("over", [
    {"cc_total": 7}, {"inp": 7}, {"out": 7}, {"cr": 7},
], ids=["cc_total", "inp", "out", "cr"])
def test_split_mismatch_with_a_nonzero_top_level_count_still_raises(cs, capsys, tmp_path, over):
    """Breaks if any one of the four zero-clauses of the accepted shape is dropped, so an
    unmeasured mismatch is priced silently."""
    main_file(tmp_path, [_zeroed(**over)])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    for field in ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens", "cache_creation_input_tokens"):
        assert field in err


def test_parent_tool_result_usage_and_cost_state_are_not_counted(cs, capsys, tmp_path):
    """Breaks if the parent's rolled-up subagent spend (toolUseResult, cost-state) is added to its own."""
    big = assistant("big", inp=900001, out=900002, cr=900003, w5=900004, w1=900005)["message"]["usage"]
    main_file(tmp_path, [
        assistant("m", inp=100, out=10, cr=5, w5=2, w1=3),
        {"type": "user", "timestamp": "2026-09-17T12:01:00.000Z",
         "message": {"role": "user", "content": CANARY},
         "toolUseResult": {"status": "completed", "usage": big, "totalTokens": 7654321}},
        {"type": "cost-state", "timestamp": "2026-09-17T12:02:00.000Z", "totalCostUSD": 12.5,
         "modelUsage": {"claude-m": {"inputTokens": 800001, "outputTokens": 800002,
                                     "cacheReadInputTokens": 800003,
                                     "cacheCreationInputTokens": 800004}}},
    ])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["by_class"] == {"input": 100, "output": 10, "cache_read": 5,
                             "cache_write_5m": 2, "cache_write_1h": 3}


def test_speed_and_inference_geo_pass_through_safe_token(cs, capsys, tmp_path):
    """Breaks if the speed or inference_geo strings are echoed raw."""
    main_file(tmp_path, [
        assistant("a", speed=CANARY, geo=CANARY),
        assistant("b", speed=None, geo=None),
        assistant("c", speed="standard", geo="not_available"),
    ])
    r = run_ok(cs, capsys, tmp_path, SID)
    assert r["modifiers"]["speed"] == {"<non-token>": 1, "<none>": 1, "standard": 1}
    assert r["modifiers"]["inference_geo"] == {"<non-token>": 1, "<none>": 1, "not_available": 1}


def test_meta_model_alias_is_ignored(cs, capsys, tmp_path):
    """Breaks if pricing keys off the meta alias, which is coarse and absent for some subagents."""
    sub_file(tmp_path, "s", [assistant("s1", model="claude-sonnet-x")],
             meta={"agentType": "explore", "model": "opus"})
    main_file(tmp_path, [assistant("m", model="claude-sonnet-x")])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 0
    assert list(json.loads(out)["by_model"]) == ["claude-sonnet-x"]
    assert "opus" not in out


def test_repeated_session_id_counts_once(cs, capsys, tmp_path):
    """Breaks if a session id listed twice is tallied twice, doubling spend with rc 0."""
    main_file(tmp_path, [assistant("a", inp=100, out=10)])
    r = run_ok(cs, capsys, tmp_path, SID, SID)
    assert r["by_class"]["input"] == 100, r["by_class"]
    assert r["by_class"]["output"] == 10, r["by_class"]


def test_window_is_half_open(cs, capsys):
    """Breaks if a record at start is dropped or a record at end is counted ([start, end))."""
    import datetime as dt
    import tempfile
    t0 = dt.datetime(2026, 9, 17, 12, 0, 0, tzinfo=dt.timezone.utc)
    t1 = dt.datetime(2026, 9, 17, 13, 0, 0, tzinfo=dt.timezone.utc)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        main_file(root, [
            assistant("before", inp=1, ts="2026-09-17T11:59:59.999Z"),
            assistant("at-start", inp=10, ts="2026-09-17T12:00:00.000Z"),
            assistant("inside", inp=100, ts="2026-09-17T12:30:00.000Z"),
            assistant("at-end", inp=1000, ts="2026-09-17T13:00:00.000Z"),
        ])
        r = cs.tally(root, [SID], start=t0, end=t1)
    assert r["by_class"]["input"] == 110, r["by_class"]
    out, err = capsys.readouterr()
    assert CANARY not in out + err


def test_missing_timestamp_reports_position_not_content(cs, capsys, tmp_path):
    """Breaks if a usage line without a timestamp is skipped silently or its content is echoed."""
    line = assistant("a")
    del line["timestamp"]
    main_file(tmp_path, [assistant("ok", ts="2026-09-17T12:00:00.000Z"), line])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    assert f"{SID}.jsonl line 2" in err
    assert "timestamp" in err


def test_naive_timestamp_is_an_error(cs, capsys, tmp_path):
    """Breaks if an offset-less timestamp is accepted and later compared against aware window bounds."""
    main_file(tmp_path, [assistant("a", ts="2026-09-17T12:00:00")])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    assert "timestamp" in err


def test_non_string_message_id_reports_type_not_value(cs, capsys, tmp_path):
    """Breaks if a non-string message.id is accepted as a dedup key or its value is echoed."""
    line = assistant("a")
    line["message"]["id"] = 123456789
    main_file(tmp_path, [line])
    rc, out, err = run(cs, capsys, tmp_path, SID)
    assert rc == 2
    assert "message.id" in err
    assert "int" in err
    assert "123456789" not in err
