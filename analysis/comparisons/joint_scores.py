"""Rank the same candidate codes with pooled and task-specific item shares."""

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean


def metric(scores, target, k):
    """Average Hit and single-target NDCG over all orderings of an exact tie."""
    if target not in scores:
        return 0.0, 0.0
    ref = scores[target]
    start = 1 + sum(v > ref for v in scores.values())
    size = sum(v == ref for v in scores.values())
    inside = range(start, min(start + size, k + 1))
    return len(inside) / size, math.fsum(1 / math.log2(i + 1) for i in inside) / size


def _number(value):
    if isinstance(value, bool):
        raise ValueError("Expected a probability or log probability, not a boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Expected a finite number") from None
    if not math.isfinite(number):
        raise ValueError("Expected a finite number")
    return number


def _id(value):
    if isinstance(value, str) and value.strip():
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise ValueError("Use a nonblank string or an integer for each ID")


def _score_request(row, k):
    if k < 1 or row["task"] not in ("search", "rec"):
        raise ValueError("Supply search or rec and a positive cutoff")
    target = _id(row["target"])
    if not isinstance(row["codes"], list):
        raise ValueError("Expected an array of codes")
    scores = {"pool": {}, "task": {}}
    code_mass = {}
    for code in row["codes"]:
        name = _id(code["id"])
        logp = _number(code["logp"])
        if logp > 0 or name in code_mass:
            raise ValueError("Use distinct codes with log probabilities <= 0")
        code_mass[name] = math.exp(logp)
        if not isinstance(code["members"], list) or not code["members"]:
            raise ValueError("List every eligible member of each candidate code")
        for rule, item_scores in scores.items():
            shares = []
            for member in code["members"]:
                item = _id(member["id"])
                share = _number(member[rule])
                if item in item_scores or not 0 < share <= 1:
                    raise ValueError("Each item needs one code and a positive share")
                item_scores[item] = logp + math.log(share)
                shares.append(share)
            if not math.isclose(math.fsum(shares), 1.0, rel_tol=1e-7):
                raise ValueError(f"Normalize {rule} shares within each code")
    if math.fsum(code_mass.values()) > 1.0000001:
        raise ValueError("Candidate codes exceed total probability one")
    result = {rule: metric(values, target, k) for rule, values in scores.items()}
    return result, target in scores["pool"]


def score(row, k):
    """Return (Hit, NDCG) under each rule for one target."""
    return _score_request(row, k)[0]


def target_changes(pairs):
    """Count changes to hit credit separately from changes in rank alone."""
    higher, lower = [], []
    discounted_only = 0
    for (ph, pn), (th, tn) in pairs:
        if th > ph:
            higher.append(th - ph)
        elif th < ph:
            lower.append(ph - th)
        elif tn != pn:
            discounted_only += 1
    return dict(
        hit_up=len(higher),
        hit_down=len(lower),
        ndcg_only=discounted_only,
        credit_gained=math.fsum(higher),
        credit_lost=math.fsum(lower),
    )


def evaluate(rows, k):
    """Count one row per click, including empty beams and targets outside the beam."""
    groups = defaultdict(list)
    covered = defaultdict(int)
    empty = defaultdict(int)
    for line, request in enumerate(rows, 1):
        try:
            scores, in_beam = _score_request(request, k)
        except KeyError as exc:
            raise ValueError(f"Row {line}: missing field {exc}") from None
        except TypeError:
            raise ValueError(f"Row {line}: expected request, code and member objects") from None
        except ValueError as exc:
            raise ValueError(f"Row {line}: {exc}") from None
        role = request["task"]
        groups[role].append((scores["pool"], scores["task"]))
        covered[role] += in_beam
        empty[role] += not request["codes"]
    if not groups:
        raise ValueError("No requests supplied")

    result = {}
    for role, pairs in groups.items():
        result[role] = {
            "requests": len(pairs),
            "target_in_beam": covered[role],
            "empty_beams": empty[role],
            "target_changes": target_changes(pairs),
        }
        for i, metric_name in enumerate(("hit", "ndcg")):
            pool = fmean(p[i] for p, _ in pairs)
            task = fmean(t[i] for _, t in pairs)
            result[role][f"{metric_name}@{k}"] = dict(pool=pool, task=task, delta=task - pool)
    return result


def _requests(handle):
    for line, record in enumerate(handle, 1):
        try:
            yield json.loads(record)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Row {line}: invalid JSON at column {exc.colno}") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "jsonl",
        type=Path,
        help="One clicked row per line. Repeat the same beam for multiple clicks on a request.",
    )
    parser.add_argument("--k", type=int, default=10, help="Item rank cutoff (default: 10)")
    args = parser.parse_args()
    try:
        with args.jsonl.open(encoding="utf-8") as handle:
            result = evaluate(_requests(handle), args.k)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
