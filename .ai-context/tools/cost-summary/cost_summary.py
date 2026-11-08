"""Tally Claude Code transcript token usage for the cost-summary dev tool.

Output carries numbers, field names and token-shaped strings only. A transcript
holds the whole conversation, so anything echoed from it can carry prompt text,
file contents or secrets into an architect's context; the tool is therefore
built so no transcript *value* can reach stdout or stderr except through
`safe_token`, and no error message is built from a value at all.

Field paths were measured:
usage lives at `message.usage` on `type == "assistant"` lines, in main and
subagent files alike. Model comes from `message.model`, never from the meta
file (an alias, and absent for some subagents).

Stdlib only; makes no network call.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z0-9._:\-]{1,80}")
UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
NON_TOKEN = "<non-token>"
NONE_KEY = "<none>"
CLASSES = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")

# No surcharge is priced. A null value is "unmarked" and priced:
# speed is null on every partial streaming copy, and costUSD matched standard rates there.
SPEED_PRICED = {"standard", NONE_KEY}
GEO_PRICED = {"global", "not_available", NONE_KEY}
LABEL = "estimate (API list price), not actual cost"
STALE_DAYS = 90


class ToolError(Exception):
    """Expected failure. Its message is built from names and types, never values."""


def safe_token(v) -> str:
    """The one chokepoint for strings echoed from a transcript or meta file."""
    if isinstance(v, str) and TOKEN_RE.fullmatch(v):
        return v
    return NON_TOKEN


@dataclass(frozen=True)
class Record:
    ts: datetime
    model: str
    agent_type: str | None  # None for the main transcript
    speed: str | None
    inference_geo: str | None
    partial: bool
    classes: dict
    split_only: bool = False  # top-level counts all zero, 5m/1h split not


def _int_field(container, key, label, where):
    v = container.get(key) if isinstance(container, dict) else None
    if type(v) is not int:
        raise ToolError(f"{where}: field {label} has type {type(v).__name__}, expected int")
    return v


def _modifier(usage, key):
    v = usage.get(key)
    return None if v is None else safe_token(v)


def read_usage(path: Path, agent_type: str | None = None) -> list[Record]:
    """Usage records from one transcript, de-duplicated by message.id (last copy wins).

    `agent_type` is the raw meta value for a subagent file, or None for a main file.
    """
    kept: dict[str, tuple[int, dict, dict, dict]] = {}
    with open(path, "r", encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                raise ToolError(f"{path.name} line {n}: unparseable JSON") from None
            if not isinstance(obj, dict) or obj.get("type") != "assistant":
                continue
            msg = obj.get("message")
            usage = msg.get("usage") if isinstance(msg, dict) else None
            if not isinstance(usage, dict):
                continue
            where = f"{path.name} line {n}"
            mid = msg.get("id")
            if not isinstance(mid, str):
                raise ToolError(f"{where}: field message.id has type {type(mid).__name__}, expected str")
            kept[mid] = (n, obj, msg, usage)  # later copy replaces earlier

    records = []
    for n, obj, msg, usage in kept.values():
        where = f"{path.name} line {n}"
        ts = obj.get("timestamp")
        try:
            if not isinstance(ts, str):
                raise ValueError
            parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError
        except ValueError:
            raise ToolError(f"{where}: field timestamp missing or unparseable") from None
        cc = usage.get("cache_creation")
        w5 = _int_field(cc, "ephemeral_5m_input_tokens", "message.usage.cache_creation.ephemeral_5m_input_tokens", where)
        w1 = _int_field(cc, "ephemeral_1h_input_tokens", "message.usage.cache_creation.ephemeral_1h_input_tokens", where)
        total = _int_field(usage, "cache_creation_input_tokens", "message.usage.cache_creation_input_tokens", where)
        inp = _int_field(usage, "input_tokens", "message.usage.input_tokens", where)
        out = _int_field(usage, "output_tokens", "message.usage.output_tokens", where)
        cread = _int_field(usage, "cache_read_input_tokens", "message.usage.cache_read_input_tokens", where)
        split_only = False
        if w5 + w1 != total:
            # The one measured mismatch: every top-level count zeroed, split
            # intact. Each clause is its own comparison; any other mismatch is unmeasured.
            if total == 0 and inp == 0 and out == 0 and cread == 0:
                split_only = True
            else:
                raise ToolError(
                    f"{where}: cache_creation.ephemeral_5m_input_tokens + "
                    f"cache_creation.ephemeral_1h_input_tokens != cache_creation_input_tokens"
                )
        classes = {
            "input": inp,
            "output": out,
            "cache_read": cread,
            "cache_write_5m": w5,
            "cache_write_1h": w1,
        }
        records.append(Record(
            ts=parsed,
            model=safe_token(msg.get("model")),
            agent_type=None if agent_type is None else safe_token(agent_type),
            speed=_modifier(usage, "speed"),
            inference_geo=_modifier(usage, "inference_geo"),
            partial=msg.get("stop_reason") is None,
            classes=classes,
            split_only=split_only,
        ))
    return records


def find_transcripts(root: Path, sid: str):
    """Return (main_path or None, [(agent_path, meta_path or None)])."""
    if not UUID_RE.fullmatch(sid):
        raise ToolError("session id is not a UUID")
    root = Path(root)
    hits = sorted(root.glob(f"*/{sid}.jsonl"))
    if len(hits) > 1:
        raise ToolError(f"session {sid}: transcript found in {len(hits)} project directories (ambiguous)")
    main = hits[0] if hits else None
    subs = []
    for p in sorted(root.glob(f"*/{sid}/subagents/agent-*.jsonl")):
        meta = p.with_name(p.stem + ".meta.json")
        subs.append((p, meta if meta.exists() else None))
    return main, subs


def _agent_type(meta: Path | None) -> str:
    if meta is None:
        return "unknown"
    try:
        obj = json.loads(meta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise ToolError(f"{meta.name}: unparseable JSON") from None
    v = obj.get("agentType") if isinstance(obj, dict) else None
    return "unknown" if v is None else v  # raw; read_usage sanitises it


def modifier_reason(speed_key: str, geo_key: str) -> str | None:
    """Why a cell cannot be priced at standard rates, or None. Speed is checked first."""
    if speed_key not in SPEED_PRICED:
        return f"speed={speed_key}"
    if geo_key not in GEO_PRICED:
        return f"inference_geo={geo_key}"
    return None


def prompt_tokens(classes: dict) -> int:
    """A request's prompt is every input-side token; output is not part of it."""
    return classes["input"] + classes["cache_read"] + classes["cache_write_5m"] + classes["cache_write_1h"]


def tier_key(prompt: int, bounds: list) -> str:
    """The one place the tier comparison is made. A prompt equal to a bound is in that bound's tier."""
    for b in bounds:
        if prompt <= b:
            return f"le:{b}"
    if bounds:
        return f"gt:{bounds[-1]}"
    return "all"


def tier_bounds(rates: dict) -> dict:
    return {m: [t["max"] for t in e["tiers"] if t["max"] is not None]
            for m, e in rates.items() if e["tiered"]}


def tally(root, sids, start: datetime | None = None, end: datetime | None = None,
          bounds: dict | None = None) -> dict:
    bounds = bounds or {}
    by_cell: dict = {}
    by_level: dict[str, Counter] = {}
    by_model: dict[str, Counter] = {}
    by_class: Counter = Counter()
    speed: Counter = Counter()
    geo: Counter = Counter()
    missing = []
    partial_messages = 0
    split_only_messages = 0
    split_only_tokens = 0

    def absorb(records):
        nonlocal partial_messages, split_only_messages, split_only_tokens
        for r in records:
            if (start is not None and r.ts < start) or (end is not None and r.ts >= end):
                continue
            level = "main" if r.agent_type is None else f"subagent:{r.agent_type}"
            cell = (by_cell.setdefault(level, {}).setdefault(r.model, {})
                    .setdefault(NONE_KEY if r.speed is None else r.speed, {})
                    .setdefault(NONE_KEY if r.inference_geo is None else r.inference_geo, {})
                    .setdefault(tier_key(prompt_tokens(r.classes), bounds.get(r.model, [])), Counter()))
            for c, v in r.classes.items():
                cell[c] += v
                by_level.setdefault(level, Counter())[c] += v
                by_model.setdefault(r.model, Counter())[c] += v
                by_class[c] += v
            speed[NONE_KEY if r.speed is None else r.speed] += 1
            geo[NONE_KEY if r.inference_geo is None else r.inference_geo] += 1
            if r.partial:
                partial_messages += 1
            if r.split_only:
                split_only_messages += 1
                split_only_tokens += r.classes["cache_write_5m"] + r.classes["cache_write_1h"]

    # One chokepoint: callers build id lists from log lines where a session repeats.
    for sid in dict.fromkeys(sids):
        main, subs = find_transcripts(Path(root), sid)
        if main is None:
            missing.append(sid)
        else:
            absorb(read_usage(main))
        for path, meta in subs:
            absorb(read_usage(path, _agent_type(meta)))

    return {
        "by_cell": by_cell,
        "by_level": {k: dict(v) for k, v in sorted(by_level.items())},
        "by_model": {k: dict(v) for k, v in sorted(by_model.items())},
        "by_class": {c: by_class.get(c, 0) for c in CLASSES},
        "missing": missing,
        "incomplete": bool(missing),
        "partial_messages": partial_messages,
        "split_only_messages": split_only_messages,
        "split_only_tokens": split_only_tokens,
        "modifiers": {"speed": dict(sorted(speed.items())), "inference_geo": dict(sorted(geo.items()))},
    }


COST_STATE_FIELDS = (
    ("inputTokens", "input"), ("outputTokens", "output"),
    ("cacheReadInputTokens", "cache_read"), ("cacheCreationInputTokens", "cache_write"),
    ("webSearchRequests", "web_search"),
)


def read_cost_state(main_path: Path) -> dict | None:
    """The last `cost-state` line of a main transcript, validated, or None.

    The line is cumulative per session id since `startTime`, so only the
    last one is read. Every error names file, line, field and a type, never a
    value or a model key.
    """
    main_path = Path(main_path)
    last = None
    with open(main_path, "r", encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                raise ToolError(f"{main_path.name} line {n}: unparseable JSON") from None
            if isinstance(obj, dict) and obj.get("type") == "cost-state":
                last = (n, obj)  # CS1: a later line replaces an earlier one
    if last is None:
        return None
    n, obj = last
    where = f"{main_path.name} line {n}"
    if obj.get("sessionId") != main_path.stem:  # CS2
        raise ToolError(f"{where}: field sessionId does not match the file")
    start = obj.get("startTime")
    if type(start) is not int:  # CS3
        raise ToolError(f"{where}: field startTime has type {type(start).__name__}, expected int")
    unknown = obj.get("hasUnknownModelCost")
    if type(unknown) is not bool:
        raise ToolError(f"{where}: field hasUnknownModelCost has type {type(unknown).__name__}, expected bool")
    usage = obj.get("modelUsage")
    if not isinstance(usage, dict):
        raise ToolError(f"{where}: field modelUsage has type {type(usage).__name__}, expected object")
    models = {}
    for key, entry in usage.items():
        if safe_token(key) != key:  # CS6: the key is never echoed, not even sanitised
            raise ToolError(f"{where}: a modelUsage key is not token-shaped")
        if not isinstance(entry, dict):
            raise ToolError(f"{where}: modelUsage entry has type {type(entry).__name__}, expected object")
        out = {}
        for src, dst in COST_STATE_FIELDS:  # CS4
            out[dst] = _int_field(entry, src, f"modelUsage.<model>.{src}", where)
        cost = entry.get("costUSD")
        if type(cost) not in (int, float):  # CS5: bool is its own type, so it is refused here
            raise ToolError(f"{where}: field modelUsage.<model>.costUSD has type {type(cost).__name__}, expected number")
        if not math.isfinite(cost):
            raise ToolError(f"{where}: field modelUsage.<model>.costUSD is not finite")
        out["cost_usd"] = cost  # unchanged; convert later only with Decimal(repr(v))
        models[key] = out
    return {"start_ms": start, "unknown_model_cost": unknown, "models": models}


def _ms_to_dt(ms: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=ms)


def _check_rates(where, usd, label):
    """Decimal rates for one usd_per_mtok table. Errors name the model and field, never a value."""
    if not isinstance(usd, dict):
        raise ToolError(f"{where}: {label} must be an object")
    out = {}
    for c, v in usd.items():
        if c not in CLASSES:
            raise ToolError(f"{where}: {label} has an unknown class")
        try:
            if not isinstance(v, str):
                raise InvalidOperation
            out[c] = Decimal(v)
        except InvalidOperation:
            raise ToolError(f"{where}: {label}.{c} is not a decimal string") from None
    return out


def load_rates(path) -> dict:
    """Validated rates: {model: {as_of: date, tiered: bool, tiers: [{max, rates}]}}.

    A flat model is one tier with max None. Every failure is a ToolError naming the
    model key (through safe_token) and the field.
    """
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError:
        raise ToolError("rates file is not readable") from None
    except json.JSONDecodeError:
        raise ToolError("rates file: unparseable JSON") from None
    models = obj.get("models") if isinstance(obj, dict) else None
    if not isinstance(models, dict):
        raise ToolError("rates file: field models must be an object")
    rates = {}
    for key, e in models.items():
        where = f"rates[{safe_token(key)}]"
        if not isinstance(e, dict):
            raise ToolError(f"{where}: entry must be an object")
        try:
            if not isinstance(e.get("as_of"), str):
                raise ValueError
            as_of = date.fromisoformat(e["as_of"])
        except ValueError:
            raise ToolError(f"{where}: field as_of must be an ISO date") from None
        src = e.get("source")
        if not (isinstance(src, str) and src.startswith("https://")):
            raise ToolError(f"{where}: field source must be an https URL")
        if "usd_per_mtok" in e and "tiers" in e:
            raise ToolError(f"{where}: usd_per_mtok and tiers are both present, expected one")
        if "usd_per_mtok" not in e and "tiers" not in e:
            raise ToolError(f"{where}: neither usd_per_mtok nor tiers is present, expected one")
        if "usd_per_mtok" in e:
            tiers = [{"max": None, "rates": _check_rates(where, e["usd_per_mtok"], "usd_per_mtok")}]
            tiered = False
        else:
            raw = e["tiers"]
            if not isinstance(raw, list) or len(raw) < 2:
                raise ToolError(f"{where}: field tiers must be a list of at least 2 entries")
            tiers = []
            for i, t in enumerate(raw):
                if not isinstance(t, dict):
                    raise ToolError(f"{where}: tiers[{i}] must be an object")
                tiers.append({"max": t.get("max_prompt_tokens"),
                              "rates": _check_rates(where, t.get("usd_per_mtok"), f"tiers[{i}].usd_per_mtok")})
            for i, t in enumerate(tiers[:-1]):
                if not (type(t["max"]) is int and t["max"] > 0):
                    raise ToolError(f"{where}: tiers[{i}].max_prompt_tokens must be a positive int")
            bs = [t["max"] for t in tiers[:-1]]
            if any(a >= b for a, b in zip(bs, bs[1:])):
                raise ToolError(f"{where}: field tiers bounds must strictly ascend")
            if tiers[-1]["max"] is not None:
                raise ToolError(f"{where}: last tier max_prompt_tokens must be null")
            tiered = True
        rates[key] = {"as_of": as_of, "tiered": tiered, "tiers": tiers}
    return rates


def _rate_row(model, rates, tier):
    """(rate table, None) or (None, reason). Exact model match only (P1)."""
    e = rates.get(model)
    if e is None:
        return None, "unknown_model"
    if not e["tiered"]:
        if tier != "all":
            return None, "tier_bounds_mismatch"
        return e["tiers"][0]["rates"], None
    if tier == "all":
        return None, "tier_unknown"
    for t in e["tiers"][:-1]:
        if tier == f"le:{t['max']}":
            return t["rates"], None
    if tier == f"gt:{e['tiers'][-2]['max']}":
        return e["tiers"][-1]["rates"], None
    return None, "tier_bounds_mismatch"


def _price_classes(classes, row):
    """({class: USD}, [classes with tokens but no published rate])."""
    usd, missing = {}, []
    for c in CLASSES:
        n = classes.get(c, 0)
        if c not in row:
            if n:
                missing.append(c)
            continue
        usd[c] = Decimal(n) * row[c] / 1_000_000
    return usd, missing


def _dec(v) -> Decimal:
    return Decimal(repr(v))  # never Decimal(float): that carries the binary expansion


@dataclass
class Estimate:
    total: Decimal
    by_level: dict
    by_model: dict
    by_class: dict
    unpriced_models: list
    unpriced_classes: dict
    partial: bool
    unpriced_modifiers: dict
    unpriced_tiers: dict
    oldest_as_of: date | None
    stale: bool
    label: str
    by_role_model: dict = field(default_factory=dict)  # {level: {model: Decimal}}


def price(t: dict, rates: dict, today: date) -> Estimate:
    total = Decimal(0)
    by_level: dict = {}
    by_role_model: dict = {}
    by_model: dict = {}
    by_class: dict = {}
    unpriced_models: set = set()
    unpriced_classes: dict = {}
    unpriced_modifiers: dict = {}
    unpriced_tiers: dict = {}
    for level, models in t["by_cell"].items():
        for model, speeds in models.items():
            for sp, geos in speeds.items():
                for geo, tiers in geos.items():
                    for tier, classes in tiers.items():
                        if not any(classes.values()):  # ZT: zero tokens cost nothing at any rate
                            continue
                        reason = modifier_reason(sp, geo)
                        if reason is not None:
                            bucket = unpriced_modifiers.setdefault(reason, {})
                            for c, n in classes.items():
                                if n:
                                    bucket[c] = bucket.get(c, 0) + n
                            continue
                        row, why = _rate_row(model, rates, tier)
                        if why == "unknown_model":
                            unpriced_models.add(model)
                            continue
                        if why is not None:
                            bucket = unpriced_tiers.setdefault(why, {}).setdefault(model, {})
                            for c, n in classes.items():
                                if n:
                                    bucket[c] = bucket.get(c, 0) + n
                            continue
                        usd, missing = _price_classes(classes, row)
                        for c in missing:
                            lst = unpriced_classes.setdefault(model, [])
                            if c not in lst:
                                lst.append(c)
                        for c, v in usd.items():
                            if v < 0:  # per amount: a negative offset by a positive still hides
                                raise ToolError(  # fixed text: names no model, session or count
                                    "a priced amount is negative (a transcript holds a negative token count)")
                            total += v
                            by_level[level] = by_level.get(level, Decimal(0)) + v
                            rm = by_role_model.setdefault(level, {})  # RM
                            rm[model] = rm.get(model, Decimal(0)) + v
                            by_model[model] = by_model.get(model, Decimal(0)) + v
                            by_class[c] = by_class.get(c, Decimal(0)) + v
    oldest = min((e["as_of"] for e in rates.values()), default=None)
    return Estimate(
        total=total, by_level=by_level, by_model=by_model, by_class=by_class,
        unpriced_models=sorted(unpriced_models), unpriced_classes=unpriced_classes,
        partial=bool(unpriced_classes), unpriced_modifiers=unpriced_modifiers,
        unpriced_tiers=unpriced_tiers, oldest_as_of=oldest,
        stale=oldest is not None and (today - oldest).days > STALE_DAYS, label=LABEL,
        by_role_model=by_role_model,
    )


def _estimate_json(est: Estimate) -> dict:
    s = lambda d: {k: str(v) for k, v in d.items()}  # noqa: E731
    return {
        "label": est.label, "total": str(est.total), "by_level": s(est.by_level),
        "by_model": s(est.by_model), "by_class": s(est.by_class),
        "unpriced_models": est.unpriced_models, "unpriced_classes": est.unpriced_classes,
        "partial": est.partial, "unpriced_modifiers": est.unpriced_modifiers,
        "unpriced_tiers": est.unpriced_tiers,
        "oldest_as_of": None if est.oldest_as_of is None else est.oldest_as_of.isoformat(),
        "stale": est.stale,
    }


def require_priced(est: Estimate) -> None:
    """Raise if the rates table could not price part of the tally.

    Names the kinds from a fixed vocabulary only: never a model id or modifier value.
    """
    kinds = [word for word, bucket in (
        ("unknown model", est.unpriced_models), ("class without a rate", est.unpriced_classes),
        ("modifier", est.unpriced_modifiers), ("tier", est.unpriced_tiers)) if bucket]
    if kinds:
        raise ToolError(f"rates table cannot price: {', '.join(kinds)}; "
                        f"extend rates.json or the cost tool")


def parse_log(path) -> list:
    """[(ts, event, step, sid)] sorted by ts. Errors name the line number, never its text."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise ToolError("session log is not readable") from None
    entries, closed = [], set()
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        f = line.split()
        if len(f) != 5:  # L1
            raise ToolError(f"log line {n}: expected 5 fields")
        ts_raw, event, step, sid, _host = f
        if event not in ("session", "close"):  # L2
            raise ToolError(f"log line {n}: event is not session or close")
        try:
            ts = datetime.fromisoformat(ts_raw)
            if ts.tzinfo is None:  # L4
                raise ValueError
        except ValueError:
            raise ToolError(f"log line {n}: timestamp unparseable or without a UTC offset") from None
        if event == "close":
            if step in closed and step != "assess":  # L6; assess may be re-run
                raise ToolError(f"log line {n}: second close for one step")
            closed.add(step)
        entries.append((ts, event, step, sid))
    entries.sort(key=lambda e: e[0])  # S
    return entries


def windows(entries) -> list:
    """[(step, start, end)], one per close line. The first opens at the earliest line."""
    out = []
    prev = entries[0][0] if entries else None  # W0
    for ts, event, step, _sid in entries:
        if event != "close":  # WC
            continue
        out.append((step, prev, ts))  # WS
        prev = ts
    return out


def _priced(root, sids, start, end, rates, today):
    t = tally(root, sids, start, end, bounds=tier_bounds(rates))  # TS
    est = price(t, rates, today)
    require_priced(est)  # RQ
    return t, est


def _usd(d: Decimal) -> str:
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def summary(topic_dir, root, rates, today) -> str:
    """The cost summary text for one plan's log. Reads only; writes nothing."""
    topic_dir = Path(topic_dir)
    entries = parse_log(topic_dir / "_ai_session_id.log")
    sessions = list(dict.fromkeys(sid for _ts, ev, _st, sid in entries if ev == "session"))
    oldest = min(e["as_of"] for e in rates.values())

    rows, total, partials, wins = [], Decimal(0), 0, windows(entries)
    for step, start, end in wins:
        t, est = _priced(root, sessions, start, end, rates, today)
        total += est.total
        partials += t["partial_messages"]
        label = safe_token(step)
        emitted = False
        for role in sorted(est.by_role_model):
            for model in sorted(est.by_role_model[role]):
                rows.append(f"| {label} | {role} | {model} | {_usd(est.by_role_model[role][model])} |")
                emitted = True
        if not emitted:  # EW
            rows.append(f"| {label} | - | - | 0.00 |")

    # Over the sessions whole, not per window: a split-only record priced only in the
    # cross-check must still be disclosed.
    whole = tally(root, sessions)
    cross, missing = [], []
    cc_sum = tl_sum = Decimal(0)
    with_figure = 0
    for sid in sessions:
        main_path, _subs = find_transcripts(root, sid)
        if main_path is None:  # MI
            missing.append(sid[:8])
            continue
        state = read_cost_state(main_path)
        if state is None:  # XN
            _t, est = _priced(root, [sid], None, None, rates, today)
            cross.append(f"| {sid[:8]} | {_usd(est.total)} | none | |")
            continue
        if any(m["web_search"] > 0 for m in state["models"].values()):  # WSR
            raise ToolError(f"session {sid[:8]}: web search requests are not priced")
        if state["unknown_model_cost"]:  # UM
            raise ToolError(f"session {sid[:8]}: Claude Code reports an unknown model cost")
        cc = sum((_dec(m["cost_usd"]) for m in state["models"].values()), Decimal(0))  # XC
        _t, est = _priced(root, [sid], _ms_to_dt(state["start_ms"]), None, rates, today)  # XS
        cross.append(f"| {sid[:8]} | {_usd(est.total)} | {_usd(cc)} | {_usd(cc - est.total)} |")
        cc_sum += cc
        tl_sum += est.total
        with_figure += 1

    lines = [
        f"# Cost summary: {topic_dir.as_posix()}", "",
        f"{LABEL}. Rates as of {oldest.isoformat()}.", "",
        "## Per step", "",
        "| step | role | model | estimate USD |", "|:--|:--|:--|--:|",
        *rows, f"| total | | | {_usd(total)} |", "",
        "## Claude Code cross-check, per session", "",
        "| session | tally USD | Claude Code USD | difference |", "|:--|--:|--:|--:|",
        *cross, f"| total | {_usd(tl_sum)} | {_usd(cc_sum)} | {_usd(cc_sum - tl_sum)} |", "",
        "## Limits", "",
        "- Transcript tokens priced at API list price. The account is a subscription, "
        "so this is not what was paid.",
        f"- Replies with no complete copy: {partials} (their output is undercounted).",
        "- Replies whose top-level token counts are all zero but whose 5m/1h cache-write split is not, "
        f"in this topic's sessions: {whole['split_only_messages']} "
        f"({whole['split_only_tokens']} cache-write tokens, priced from the split as recorded; "
        "their output is undercounted).",
        "- A step's window ends at its close line. Spend before the earliest log line "
        "or after the last close is in no step.",
        "- A session that also worked another topic is counted in full here as well.",
        "- Claude Code's figure covers each session from its own startTime. It includes side calls "
        "that leave no transcript record, uses Claude Code's own price table, and is out of date "
        "for a session that has not restarted, cleared or switched since its last cost-state line. "
        "The cross-check total covers only sessions that have a figure.",
        f"- Not found on this host: {', '.join(missing) if missing else 'none'}", "",
        f"Estimated cost (API list price, rates as of {oldest.isoformat()}): ${_usd(total)}; "
        f"steps {len(wins)}, sessions {len(sessions)}{', INCOMPLETE' if missing else ''}. "
        f"Claude Code's own figure: ${_usd(cc_sum)} against a tally of ${_usd(tl_sum)} "
        f"on {with_figure} of {len(sessions)} sessions.",
    ]
    return "\n".join(lines) + "\n"


TOPIC_RE = re.compile(r"tasks/[a-z0-9]+(-[a-z0-9]+)*")  # G1 prefix, G2 kebab body


def _summary_cli(args) -> int:
    if len(args) != 1:  # X
        raise ToolError("usage: cost_summary.py summary TOPIC")
    if not TOPIC_RE.fullmatch(args[0]):  # G3
        raise ToolError("topic must be tasks/<kebab-case-name>")
    topic = args[0]
    rates = load_rates(Path(__file__).parent / "rates.json")
    text = summary(Path(topic), Path.home() / ".claude" / "projects", rates, date.today())
    sys.stdout.write(text)
    with open(Path(topic) / "cost-summary.md", "w", encoding="utf-8") as fh:  # WF
        fh.write(text)
    return 0


def main(argv) -> int:
    try:
        if argv and argv[0] == "summary":
            return _summary_cli(argv[1:])
        # Hand-parsed: argparse errors echo the offending argument text.
        usage = "usage: cost_summary.py tally --projects-root P [--rates F] SID..."
        if len(argv) < 4 or argv[0] != "tally" or argv[1] != "--projects-root":
            raise ToolError(usage)
        rates = None
        sids = argv[3:]
        if sids[0] == "--rates":
            if len(sids) < 3:
                raise ToolError(usage)
            rates = load_rates(sids[1])
            sids = sids[2:]
        t = tally(argv[2], sids, bounds=None if rates is None else tier_bounds(rates))
        if rates is not None:
            t["estimate"] = _estimate_json(price(t, rates, date.today()))
        print(json.dumps(t, sort_keys=True, indent=2))
        return 0
    except ToolError as e:
        print(f"cost-summary: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - last-resort handler, type name only
        print(f"cost-summary: internal error {type(e).__name__}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
