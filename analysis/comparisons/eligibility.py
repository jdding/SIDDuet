"""Paired change in task gains under two Qilin eligibility rules."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
COHORT = ROOT / "analysis/cohort_sensitivity"
spec = importlib.util.spec_from_file_location("cohort", COHORT / "replay.py")
co = importlib.util.module_from_spec(spec)
spec.loader.exec_module(co)
af = co.af


def paired(stats, seed, draws=10000):
    """One multiplicity per user across both tasks and both eligibility rules."""
    rng = np.random.default_rng(seed)
    n = len(stats)
    results = []
    for start in range(0, draws, 128):
        size = min(draws - start, 128)
        weights = np.array([np.bincount(rng.integers(n, size=n), minlength=n)
                            for _ in range(size)])
        sums = (weights @ stats.reshape(n, -1)).reshape(size, 2, 2, 2)
        valid = sums[(sums[..., 1] > 0).all(axis=(1, 2))]
        gain = valid[..., 0] / valid[..., 1]
        diff = gain[:, :, 0] - gain[:, :, 1]
        results.extend(diff[:, 1] - diff[:, 0])
    if len(results) < .99 * draws:
        raise ValueError("Too few valid draws")
    return dict(draws=draws, valid_draws=len(results), users=n, seed=seed,
                family95=np.quantile(results, [.0125, .9875]).tolist())


def evaluate(path, expected, seed):
    rows = {k: af.read_requests(path / (k + ".jsonl"), k)
            for k in ("train", "validation", "audit")}
    catalog = set(map(str, json.loads((ROOT / "data/native_exports/cohort.json").read_text())))
    view = dict(name="gensar_shared2", depth=2,
                path=str(ROOT / "data/native_exports/native_maps/gensar_semantic.csv"))
    complete = af.Mapping.from_spec(view, catalog)
    eligible = af.Mapping.from_spec(view, co.eligible_items(rows["train"], complete.items))
    gains = []
    requests = []
    for j, mapping in enumerate((complete, eligible)):
        fitted = co.cached_fit(af.encode(rows["train"], mapping),
                               af.encode(rows["validation"], mapping), mapping)
        audit = af.encode(rows["audit"], mapping)
        delta = co.delta(audit, fitted)
        gain = co.rolemean(delta, audit)
        co.compare(gain, expected[j])
        gains.append(gain)
        requests.append({r: int((audit["request_roles"] == i).sum())
                         for i, r in enumerate(af.ROLES)})
        if j == 0:
            users = sorted({row["user_hash"] for row in audit["rows"]})
            key = {u: i for i, u in enumerate(users)}
            stats = np.zeros((len(users), 2, 2, 2))
        for row, role, value in zip(audit["rows"], audit["request_roles"], delta):
            stats[key[row["user_hash"]], j, role] += [value, 1]
    before, after = [v["search"] - v["rec"] for v in gains]
    return dict(gain=gains, requests=requests, items=[len(complete.items), len(eligible.items)],
                change=after - before, bootstrap=paired(stats, seed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-inputs", type=Path, required=True)
    parser.add_argument("--additional-inputs", type=Path, required=True)
    args = parser.parse_args()
    paths = dict(first=args.first_inputs, additional=args.additional_inputs)
    co.check_bindings(paths, json.loads((COHORT / "INPUTS.json").read_text()))
    full = json.loads((ROOT / "reports/comparisons/selection.json").read_text())
    limited = json.loads((ROOT / "reports/cohort_sensitivity/RESULTS.json").read_text())
    other = {w["window"]: w["training_only"]["gain"] for w in limited["windows"]}
    output = {k: evaluate(path, [full[k]["always_conditioned_gain"], other[k]], 12120 + i)
              for i, (k, path) in enumerate(paths.items())}
    print(json.dumps(output, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
