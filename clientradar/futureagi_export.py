"""Offline, aggregate-only evaluation report for optional manual Future AGI import.

No automatic telemetry, external SDK, endpoint, credentials, provider calls, or
filesystem access. CLI consumes bounded JSON on stdin and emits one JSONL row.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter

MAX_ROWS = 10_000
MAX_INPUT_BYTES = 1_048_576
MAX_LATENCY_MS = 86_400_000
EXPECTED = frozenset({"qualified", "excluded", "unknown"})
OBSERVED = {
    "qualified": "qualified",
    "excluded": "excluded",
    "unknown": "unknown",
    "hold": "unknown",
    "pending": "unknown",
    "strong": "unknown",
    "discovery": "unknown",
}
REQUIRED_FIELDS = frozenset({"expected", "observed"})
ALLOWED_FIELDS = REQUIRED_FIELDS | {"latency_ms"}


def _ratio(n: int, d: int) -> float | None:
    return round(n / d, 6) if d else None


def _quantile_nearest_rank(values: list[float], proportion: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[math.ceil(proportion * len(ordered)) - 1], 3)


def aggregate_evaluation(rows: object) -> dict[str, object]:
    """Accept only status pairs and optional latency; return safe group metrics.

    Unknown gold labels are not counted as true or false in precision/recall.
    Report them separately and never equate an empty denominator with success.
    """
    if type(rows) is not list or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("input must be a bounded nonempty array")
    matrix: Counter[tuple[str, str]] = Counter()
    latencies: list[float] = []
    for row in rows:
        if type(row) is not dict or not REQUIRED_FIELDS <= row.keys() <= ALLOWED_FIELDS:
            raise ValueError("unexpected evaluation fields")
        expected, observed = row["expected"], row["observed"]
        if type(expected) is not str or expected not in EXPECTED:
            raise ValueError("invalid expected status")
        if type(observed) is not str or observed not in OBSERVED:
            raise ValueError("invalid observed status")
        matrix[(expected, OBSERVED[observed])] += 1
        if "latency_ms" in row:
            val = row["latency_ms"]
            if type(val) not in (int, float):
                raise ValueError("invalid latency")
            if not 0 <= val <= MAX_LATENCY_MS:
                raise ValueError("invalid latency")
            latencies.append(float(val))

    labeled = sum(matrix[(e, o)] for e in ("qualified", "excluded") for o in EXPECTED)
    correct = matrix[("qualified", "qualified")] + matrix[("excluded", "excluded")]
    tp = matrix[("qualified", "qualified")]
    fp = matrix[("excluded", "qualified")]
    gold_positive = sum(matrix[("qualified", o)] for o in EXPECTED)
    abstention = sum(matrix[(e, "unknown")] for e in EXPECTED)
    unknown = sum(matrix[("unknown", o)] for o in EXPECTED)
    known_abstentions = matrix[("qualified", "unknown")] + matrix[("excluded", "unknown")]
    result: dict[str, object] = {
        "schema": "clientradar-evaluation-aggregate-v1",
        "mode": "local_aggregate_only",
        "sample_count": len(rows),
        "known_gold_count": labeled,
        "unknown_gold_count": unknown,
        "correct_known_count": correct,
        "known_gold_exact_accuracy": _ratio(correct, labeled),
        "decision_coverage": _ratio(len(rows) - abstention, len(rows)),
        "known_gold_decision_coverage": _ratio(labeled - known_abstentions, labeled),
        "qualified_precision_known_gold": _ratio(tp, tp + fp),
        "qualified_recall_known_gold": _ratio(tp, gold_positive),
        "qualification_false_positives_known_gold": fp,
        "unknown_gold_qualified_predictions": matrix[("unknown", "qualified")],
        "latency_sample_count": len(latencies),
        "latency_p50_ms_nearest_rank": _quantile_nearest_rank(latencies, .50),
        "latency_p95_ms_nearest_rank": _quantile_nearest_rank(latencies, .95),
        "latency_p99_ms_nearest_rank": _quantile_nearest_rank(latencies, .99),
    }
    for e in sorted(EXPECTED):
        for o in sorted(EXPECTED):
            result[f"gold_{e}_pred_{o}"] = matrix[(e, o)]
    return result


def _strict_object(items: list[tuple[str, object]]) -> dict[str, object]:
    row: dict[str, object] = {}
    for name, value in items:
        if name in row:
            raise ValueError("duplicate evaluation field")
        row[name] = value
    return row


def _invalid_constant(_: str) -> None:
    raise ValueError("invalid numeric constant")


def evaluate_json(data: bytes) -> str:
    """Return one JSONL row, preferring a constant error to echoing input."""
    if type(data) is not bytes or len(data) > MAX_INPUT_BYTES:
        raise ValueError("invalid input length")
    try:
        rows = json.loads(data.decode("utf-8"), object_pairs_hook=_strict_object,
                          parse_constant=_invalid_constant)
        return json.dumps(aggregate_evaluation(rows), ensure_ascii=False, sort_keys=True,
                          allow_nan=False, separators=(",", ":")) + "\n"
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise ValueError("invalid evaluation input") from None


def main() -> int:
    if len(sys.argv) != 1:
        print("Supply status-only JSON array through stdin; aggregate JSONL on stdout.",
              file=sys.stderr)
        return 2
    try:
        data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        sys.stdout.write(evaluate_json(data))
        return 0
    except (OSError, ValueError):
        print("Invalid or unavailable bounded evaluation input.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
