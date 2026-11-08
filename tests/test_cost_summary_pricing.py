"""cost_summary pricing: exact dollars, and nothing priced by guesswork.

The guard under test is that a number which looks like a cost is only produced when
the model, the modifier cell and the prompt-size tier are all known. Everything
else is reported as unpriced with its reason. Transcript tests plant CANARY in
message content and assert it never reaches stdout or stderr.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL_DIR = REPO / ".ai-context" / "tools" / "cost-summary"
TOOL = TOOL_DIR / "cost_summary.py"
TRACKED_RATES = TOOL_DIR / "rates.json"
CANARY = "CANARY content 7f3a"
SID = "11111111-2222-3333-4444-555555555555"
AS_OF = date(2026, 10, 1)
SRC = "https://example.test/pricing"


def _load():
    spec = importlib.util.spec_from_file_location("cost_summary_pricing_under_test", TOOL)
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


def assistant(mid, inp=0, out=0, cr=0, w5=0, w1=0, model="claude-a", speed="standard",
              geo="global"):
    usage = {
        "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
        "cache_creation_input_tokens": w5 + w1,
        "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1},
        "speed": speed, "inference_geo": geo,
    }
    return {"type": "assistant", "timestamp": "2026-09-17T12:00:00.000Z", "uuid": "u-" + mid,
            "message": {"id": mid, "model": model, "stop_reason": "end_turn",
                        "content": [{"type": "text", "text": CANARY}], "usage": usage}}


def write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n", encoding="utf-8")


def main_file(root, lines):
    write(root / "proj" / f"{SID}.jsonl", lines)


def sub_file(root, name, lines, agent_type):
    base = root / "proj" / SID / "subagents"
    write(base / f"agent-{name}.jsonl", lines)
    (base / f"agent-{name}.meta.json").write_text(json.dumps({"agentType": agent_type}), encoding="utf-8")


def flat(a, b, c, d, e):
    return {"input": a, "output": b, "cache_read": c, "cache_write_5m": d, "cache_write_1h": e}


def entry(usd=None, tiers=None, as_of=AS_OF.isoformat(), source=SRC):
    e = {"as_of": as_of, "source": source}
    if usd is not None:
        e["usd_per_mtok"] = usd
    if tiers is not None:
        e["tiers"] = tiers
    return e


CLAUDE_A = entry(flat("1.00", "2.00", "0.10", "1.25", "2.00"))
CLAUDE_B = entry({"input": "3.00"})  # no cache_write_1h on purpose


def tiered_t(bounds_list):
    """claude-t tier entries: low rows 1.00 across, high rows 2.00 across."""
    return [{"max_prompt_tokens": b, "usd_per_mtok": flat(*(["1.00"] * 5))} for b in bounds_list[:-1]] + \
           [{"max_prompt_tokens": bounds_list[-1], "usd_per_mtok": flat(*(["2.00"] * 5))}]


def rates_file(tmp_path, models, name="rates.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"schema": 1, "models": models}), encoding="utf-8")
    return p


def load(cs, tmp_path, models):
    return cs.load_rates(rates_file(tmp_path, models))


def priced(cs, tmp_path, rates, lines, today=date(2026, 10, 9), sub=None):
    root = tmp_path / "t"
    main_file(root, lines)
    for name, (agent, sub_lines) in (sub or {}).items():
        sub_file(root, name, sub_lines, agent)
    t = cs.tally(root, [SID], bounds=cs.tier_bounds(rates))
    return cs.price(t, rates, today)


def test_estimate_pins_exact_dollars(cs, tmp_path):
    """Breaks if any class is priced at another class's rate or the per-million scaling is wrong."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1_000_000, out=500_000, cr=2_000_000,
                                                 w5=400_000, w1=100_000)])
    assert est.total == Decimal("2.90"), est.total


def test_unknown_model_is_unpriced_not_neighbour_priced(cs, tmp_path):
    """Breaks if an id that merely starts like a known model is priced at that model's rate (P1)."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1_000_000, model="claude-a-x")])
    assert est.unpriced_models == ["claude-a-x"], est.unpriced_models
    assert est.total == Decimal(0), est.total


def test_class_without_rate_marks_partial(cs, tmp_path):
    """Breaks if tokens in a class with no published rate silently cost zero and the total looks complete (P3)."""
    rates = load(cs, tmp_path, {"claude-b": CLAUDE_B})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1_000_000, w1=5, model="claude-b")])
    assert est.partial is True, est.partial
    assert est.unpriced_classes == {"claude-b": ["cache_write_1h"]}, est.unpriced_classes


def test_rates_entry_without_iso_as_of_is_rejected(cs, tmp_path):
    """Breaks if a rate with no usable date loads, leaving staleness unknowable (P4a)."""
    for bad in ("yesterday", None, 20261001):
        with pytest.raises(cs.ToolError) as ei:
            load(cs, tmp_path, {"claude-a": entry(flat("1", "1", "1", "1", "1"), as_of=bad)})
        assert "as_of" in str(ei.value)
        assert "claude-a" in str(ei.value)


def test_rates_entry_without_https_source_is_rejected(cs, tmp_path):
    """Breaks if a rate with no verifiable source loads (P4b)."""
    for bad in ("http://example.test/p", "example.test", None):
        with pytest.raises(cs.ToolError) as ei:
            load(cs, tmp_path, {"claude-a": entry(flat("1", "1", "1", "1", "1"), source=bad)})
        assert "source" in str(ei.value)


def test_staleness_warns_past_90_days(cs, tmp_path):
    """Breaks if rates older than 90 days are presented as current (P2)."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1)], today=AS_OF + timedelta(days=91))
    assert est.stale is True
    assert est.oldest_as_of == AS_OF


def test_staleness_silent_at_exactly_90_days(cs, tmp_path):
    """Breaks if the boundary is off by one and a 90-day-old file warns."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1)], today=AS_OF + timedelta(days=90))
    assert est.stale is False


def test_output_is_labelled_an_estimate(cs, capsys, tmp_path):
    """Breaks if the tool prints a dollar figure that reads as actual spend (P5)."""
    rf = rates_file(tmp_path, {"claude-a": CLAUDE_A})
    root = tmp_path / "t"
    main_file(root, [assistant("a", inp=1_000_000)])
    rc = cs.main(["tally", "--projects-root", str(root), "--rates", str(rf), SID])
    out, err = capsys.readouterr()
    assert rc == 0, err
    assert "estimate (API list price), not actual cost" in out
    assert json.loads(out)["estimate"]["total"] == "1.00"
    assert CANARY not in out and CANARY not in err


def _negative_run(cs, tmp_path, capsys, w5, w1):
    """Run the CLI over one record whose top-level counts are all zero and whose split is (w5, w1)."""
    rec = assistant("n", w5=w5, w1=w1)
    rec["message"]["usage"]["cache_creation_input_tokens"] = 0
    rf = rates_file(tmp_path, {"claude-a": CLAUDE_A})
    root = tmp_path / "t"
    main_file(root, [rec])
    rc = cs.main(["tally", "--projects-root", str(root), "--rates", str(rf), SID])
    out, err = capsys.readouterr()
    return rc, out, err


@pytest.mark.parametrize("w5, w1", [(-5, 0), (-5, 5)], ids=["split_below_total", "offset_by_positive"])
def test_a_negative_priced_amount_is_an_error_even_when_offset(cs, capsys, tmp_path, w5, w1):
    """Breaks if a negative token count is priced as a negative cost (any negative cost is an
    error), or if the check looks only at the total so a positive amount hides it."""
    rc, out, err = _negative_run(cs, tmp_path, capsys, w5, w1)
    assert rc == 2, (out, err)
    assert "a priced amount is negative" in err
    assert "claude-a" not in err and SID not in err and CANARY not in err
    assert out == ""


def test_tracked_rates_file_is_valid(cs):
    """Breaks if the shipped rates file stops loading or Haiku 5.5 loses its prompt-size tiers. Shape only, never freshness."""
    rates = cs.load_rates(TRACKED_RATES)
    raw = json.loads(TRACKED_RATES.read_text(encoding="utf-8"))["models"]["claude-haiku-5-5"]
    assert "usd_per_mtok" not in raw
    assert [t["max_prompt_tokens"] for t in raw["tiers"]] == [100000, None]
    assert len(rates["claude-haiku-5-5"]["tiers"]) == 2
    assert cs.tier_bounds(rates)["claude-haiku-5-5"] == [100000]
    assert "claude-sonnet-5-5" in rates


def test_fast_speed_is_unpriced_with_reason(cs, tmp_path):
    """Breaks if fast-mode tokens are priced at standard rates, understating a surcharge."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1_000_000, speed="fast")])
    assert est.unpriced_modifiers == {"speed=fast": {"input": 1000000}}, est.unpriced_modifiers
    assert est.total == Decimal(0)


def test_us_geo_is_unpriced_with_reason(cs, tmp_path):
    """Breaks if US-residency tokens are priced at standard rates, understating the 1.1x."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [assistant("a", inp=1_000_000, geo="us")])
    assert est.unpriced_modifiers == {"inference_geo=us": {"input": 1000000}}, est.unpriced_modifiers
    assert est.total == Decimal(0)


def test_standard_unmarked_and_not_available_are_priced(cs, tmp_path):
    """Breaks if any allowed speed or geo value is unpriced, or the E-b null-is-unmarked ruling is lost.

    Each record sits on a distinct value so removing one member from either
    allowed set changes the total by a different amount.
    """
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A})
    est = priced(cs, tmp_path, rates, [
        assistant("r1", inp=1_000_000, speed="standard", geo="global"),
        assistant("r2", inp=2_000_000, speed=None, geo="not_available"),
        assistant("r3", inp=4_000_000, speed="standard", geo=None),
        assistant("r4", inp=8_000_000, speed=None, geo="global"),
    ])
    assert est.total == Decimal("15.00"), est.total
    assert est.unpriced_modifiers == {}


def test_each_level_is_priced_by_its_own_models(cs, tmp_path):
    """Breaks if a subagent level is priced at the main session's model."""
    rates = load(cs, tmp_path, {"claude-a": CLAUDE_A, "claude-b": CLAUDE_B})
    est = priced(cs, tmp_path, rates, [assistant("m", inp=1_000_000, model="claude-a")],
                 sub={"x": ("coder", [assistant("s", inp=1_000_000, model="claude-b")])})
    assert est.by_level == {"main": Decimal("1.00"), "subagent:coder": Decimal("3.00")}, est.by_level


def test_rate_forms_are_exclusive(cs, tmp_path):
    """Breaks if an entry with both flat and tiered rates, or neither, loads and one is silently chosen."""
    both = entry(flat("1", "1", "1", "1", "1"), tiers=tiered_t([100000, None]))
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": both})
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry()})


def test_tier_bounds_must_ascend(cs, tmp_path):
    """Breaks if unordered bounds load, making the first-match tier choice depend on file order."""
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([100000, 50000, None]))})


def test_last_tier_must_be_unbounded_and_tiers_at_least_two(cs, tmp_path):
    """Breaks if a prompt above every bound has no tier, or a single tier is accepted as tiered."""
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([100000, 200000]))})
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([None]))})


def test_tier_bound_must_be_positive_int(cs, tmp_path):
    """Breaks if a bool (an int subclass) or a non-positive bound loads as a valid threshold."""
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([True, 100000, None]))})
    with pytest.raises(cs.ToolError):
        load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([0, 100000, None]))})


def test_prompt_size_selects_tier_inclusive_at_bound(cs, tmp_path):
    """Breaks if the bound itself falls in the high tier, or any prompt component stops counting toward it.

    A is exactly 100000 prompt tokens (low tier). B adds one input token (high
    tier). Output is 1 in both and must not push A over the bound.
    """
    rates = load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([100000, None]))})
    a = priced(cs, tmp_path / "a", rates, [assistant("a", inp=0, cr=50000, w5=25000, w1=25000,
                                                      out=1, model="claude-t")])
    b = priced(cs, tmp_path / "b", rates, [assistant("b", inp=1, cr=50000, w5=25000, w1=25000,
                                                      out=1, model="claude-t")])
    assert a.total == Decimal("0.100001"), a.total
    assert b.total == Decimal("0.200004"), b.total


def test_tiered_model_tallied_without_bounds_is_unpriced(cs, tmp_path):
    """Breaks if a tiered model tallied with no bounds (key "all") is priced at some tier instead of flagged."""
    rates = load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([100000, None]))})
    root = tmp_path / "t"
    main_file(root, [assistant("a", inp=1_000_000, model="claude-t")])
    est = cs.price(cs.tally(root, [SID]), rates, date(2026, 10, 9))
    assert est.unpriced_tiers == {"tier_unknown": {"claude-t": {"input": 1000000}}}, est.unpriced_tiers
    assert est.total == Decimal(0), est.total


def test_bounds_mismatch_is_unpriced(cs, tmp_path):
    """Breaks if a tier key built from other bounds is priced anyway, or a flat model accepts a tier key."""
    rates = load(cs, tmp_path, {"claude-t": entry(tiers=tiered_t([100000, None])), "claude-a": CLAUDE_A})
    classes = flat(1_000_000, 0, 0, 0, 0)

    def cell(model, key):
        return {"by_cell": {"main": {model: {"standard": {"global": {key: classes}}}}}}

    est = cs.price(cell("claude-t", "le:50000"), rates, date(2026, 10, 9))
    assert "tier_bounds_mismatch" in est.unpriced_tiers, est.unpriced_tiers
    assert est.total == Decimal(0), est.total
    est = cs.price(cell("claude-a", "le:100000"), rates, date(2026, 10, 9))
    assert "tier_bounds_mismatch" in est.unpriced_tiers, est.unpriced_tiers
    assert est.total == Decimal(0), est.total
