"""cost_summary cost-state reader.

The guard under test is that only the last cost-state line is read, wrong-typed or
foreign values raise, and nothing read from the file is echoed. Every transcript test
plants CANARY in a message-content field and asserts it is absent.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / ".ai-context" / "tools" / "cost-summary" / "cost_summary.py"
CANARY = "CANARY content 7f3a"
SID = "11111111-2222-3333-4444-555555555555"
T0 = datetime(2026, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
START_MS = int(T0.timestamp() * 1000)


def _load():
    spec = importlib.util.spec_from_file_location("cost_state_reader_under_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolves annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def cs():
    return _load()


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S") + ".000Z"


def assistant(mid, at=T0, inp=0, out=0, cr=0, w5=0, w1=0, model="claude-a"):
    usage = {
        "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
        "cache_creation_input_tokens": w5 + w1,
        "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1},
        "speed": "standard", "inference_geo": "global",
    }
    return {"type": "assistant", "timestamp": iso(at), "uuid": "u-" + mid,
            "message": {"id": mid, "model": model, "stop_reason": "end_turn",
                        "content": [{"type": "text", "text": CANARY}], "usage": usage}}


def usage_entry(inp=30, out=500, cr=1000, cw=300, web=0, cost=0.0123):
    return {"inputTokens": inp, "outputTokens": out, "cacheReadInputTokens": cr,
            "cacheCreationInputTokens": cw, "webSearchRequests": web, "costUSD": cost}


def cost_state(models=None, start_ms=START_MS, unknown=False, sid=SID):
    return {"type": "cost-state", "sessionId": sid, "startTime": start_ms,
            "hasUnknownModelCost": unknown, "totalCostUSD": 0.0123,
            "modelUsage": {"claude-a": usage_entry()} if models is None else models}


def base_tally(**kw):
    args = dict(inp=30, out=400, cr=1000, w5=100, w1=200)
    args.update(kw)
    return assistant("m1", **args)


def write_main(root: Path, lines):
    p = root / "proj" / f"{SID}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(l) for l in lines) + "\n", encoding="utf-8")
    return p


def clean(obj, err=None):
    """The canary must be in neither the returned dict (serialised) nor any error text."""
    assert CANARY not in json.dumps(obj, default=str), "transcript content reached the result"
    if err is not None:
        assert CANARY not in str(err), "transcript content reached an error message"


def test_last_cost_state_line_is_read(cs, tmp_path):
    """Breaks if an earlier cumulative line is read: it would understate the session (input 10, not 30).

    Also breaks if costUSD is altered on the way through (zeroed or rounded): later steps
    price from that number, so it must arrive exactly as written, as a float.
    """
    p = write_main(tmp_path, [base_tally(),
                              cost_state({"claude-a": usage_entry(inp=10)}),
                              cost_state()])
    got = cs.read_cost_state(p)
    assert got["models"]["claude-a"]["input"] == 30, got
    assert got["models"]["claude-a"]["cost_usd"] == 0.0123, got
    assert type(got["models"]["claude-a"]["cost_usd"]) is float, got
    clean(got)


def test_no_cost_state_line_gives_none(cs, tmp_path):
    """Breaks if a session with no cost-state line is given an invented one instead of None."""
    p = write_main(tmp_path, [base_tally()])
    assert cs.read_cost_state(p) is None


def test_non_integer_token_field_reports_type_not_value(cs, tmp_path):
    """Breaks if a wrong-typed token field is accepted, or its value (here the canary) is echoed in the error."""
    p = write_main(tmp_path, [base_tally(), cost_state({"claude-a": usage_entry(inp=CANARY)})])
    with pytest.raises(cs.ToolError) as e:
        cs.read_cost_state(p)
    assert "inputTokens" in str(e.value) and "str" in str(e.value), str(e.value)
    clean({}, e.value)


def test_non_numeric_cost_reports_type_not_value(cs, tmp_path):
    """Breaks if a bool costUSD (an int subclass) is read as a number, which would price a session at 1 USD."""
    p = write_main(tmp_path, [base_tally(), cost_state({"claude-a": usage_entry(cost=True)})])
    with pytest.raises(cs.ToolError) as e:
        cs.read_cost_state(p)
    assert "bool" in str(e.value), str(e.value)
    clean({}, e.value)


def test_session_id_mismatch_is_an_error(cs, tmp_path):
    """Breaks if a cost-state line for another session (a copied or misplaced file) is attributed to this one."""
    other = "99999999-2222-3333-4444-555555555555"
    p = write_main(tmp_path, [base_tally(), cost_state(sid=other)])
    with pytest.raises(cs.ToolError) as e:
        cs.read_cost_state(p)
    assert "sessionId" in str(e.value), str(e.value)
    clean({}, e.value)


def test_non_token_model_key_is_an_error_without_echo(cs, tmp_path):
    """Breaks if a model key from the file is used or echoed unsanitised: it is transcript text."""
    p = write_main(tmp_path, [base_tally(), cost_state({CANARY: usage_entry()})])
    with pytest.raises(cs.ToolError) as e:
        cs.read_cost_state(p)
    clean({}, e.value)


def test_non_integer_start_time_reports_type_not_value(cs, tmp_path):
    """Breaks if a float or bool startTime is accepted: it would shift the tally window and the late-start test.

    A bool is an int subclass, so it is the case an isinstance check would let through.
    """
    for i, bad in enumerate((1.5, True)):
        p = write_main(tmp_path / str(i), [base_tally(), cost_state(start_ms=bad)])
        with pytest.raises(cs.ToolError) as e:
            cs.read_cost_state(p)
        assert "startTime" in str(e.value) and type(bad).__name__ in str(e.value), str(e.value)
        clean({}, e.value)


def test_non_finite_cost_is_an_error(cs, tmp_path):
    """Breaks if NaN or Infinity costUSD is accepted: json.loads parses both, and either would poison every later sum."""
    for i, bad in enumerate((float("nan"), float("inf"))):
        p = write_main(tmp_path / str(i), [base_tally(), cost_state({"claude-a": usage_entry(cost=bad)})])
        with pytest.raises(cs.ToolError) as e:
            cs.read_cost_state(p)
        assert "costUSD" in str(e.value), str(e.value)
        clean({}, e.value)


def test_non_bool_unknown_model_cost_is_an_error(cs, tmp_path):
    """Breaks if hasUnknownModelCost = 0 is read as False: a session with an unpriced model would look fully priced."""
    p = write_main(tmp_path, [base_tally(), cost_state(unknown=0)])
    with pytest.raises(cs.ToolError) as e:
        cs.read_cost_state(p)
    assert "hasUnknownModelCost" in str(e.value) and "int" in str(e.value), str(e.value)
    clean({}, e.value)
