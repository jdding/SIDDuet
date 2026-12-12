"""Compare two within-code rules using the same candidate code log scores."""
import argparse
import json
import math
from collections import defaultdict
from statistics import fmean


def metric(scores, target, k):
    """Expected hit and single-target NDCG under uniform ordering of exact ties."""
    if target not in scores:
        return 0., 0.
    ref = scores[target]
    start = 1 + sum(v > ref for v in scores.values())
    size = sum(v == ref for v in scores.values())
    inside = range(start, min(start + size, k + 1))
    return len(inside) / size, math.fsum(1 / math.log2(i + 1) for i in inside) / size


def score(row, k):
    if k < 1 or row["task"] not in ("search", "rec") or not row["target"]:
        raise ValueError("Supply a task, a target and a positive cutoff")
    store = {"pool": {}, "task": {}}
    codes = set()
    for code in row["codes"]:
        logp = float(code["logp"])
        if not math.isfinite(logp) or logp > 0 or not code["id"] or code["id"] in codes:
            raise ValueError("Expected distinct codes and finite code log probabilities <= 0")
        codes.add(code["id"])
        for name, scores in store.items():
            probs = []
            for member in code["members"]:
                item, p = member["id"], float(member[name])
                if not item or item in scores or not (0 < p <= 1):
                    raise ValueError("Expected disjoint memberships and positive conditional mass")
                scores[item] = logp + math.log(p)
                probs.append(p)
            if not math.isclose(math.fsum(probs), 1., rel_tol=1e-7):
                raise ValueError("Normalize member probabilities separately in each code")
    if math.fsum(math.exp(float(c["logp"])) for c in row["codes"]) > 1.0000001:
        raise ValueError("Candidate codes exceed total probability one")
    return {name: metric(values, row["target"], k) for name, values in store.items()}


def target_changes(pairs):
    """Partition changed targets and sum the actual Hit credit, including ties."""
    higher, lower = [], []
    discounted_only = 0
    for (ph, pn), (th, tn) in pairs:
        if th > ph:
            higher.append(th - ph)
        elif th < ph:
            lower.append(ph - th)
        elif tn != pn:
            discounted_only += 1
    return dict(hit_up=len(higher), hit_down=len(lower), ndcg_only=discounted_only,
                credit_gained=math.fsum(higher), credit_lost=math.fsum(lower))


def evaluate(rows, k):
    sums = defaultdict(list)
    for request in rows:
        scores = score(request, k)
        sums[request["task"]].append(scores)
    if not sums:
        raise ValueError("No requests supplied")
    result = {}
    for role, group in sums.items():
        result[role] = {"requests": len(group),
                        "target_changes": target_changes((r["pool"], r["task"]) for r in group)}
        for i, metric_name in enumerate(("hit", "ndcg")):
            pool, task = [fmean(r[x][i] for r in group) for x in ("pool", "task")]
            result[role][f"{metric_name}@{k}"] = dict(pool=pool, task=task, delta=task-pool)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=argparse.FileType("r", encoding="utf-8"))
    parser.add_argument("--k", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(evaluate((json.loads(line) for line in args.jsonl), args.k), indent=2))
