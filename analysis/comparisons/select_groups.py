"""Evaluate above-median training JSD against equally many random groups."""
import argparse
import importlib.util
import json

from verify_results import reach_by_request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "cohort", ROOT / "analysis/cohort_sensitivity/replay.py")
CO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CO)
AF = CO.af


def selection(fit, m):
    counts, totals = fit["counts"], fit["totals"]
    ok = (totals > 0).all(axis=0) & (m.sizes > 1)
    probs = np.divide(counts, totals[:, m.group], out=np.zeros_like(counts),
                      where=totals[:, m.group] > 0)
    mid = probs.mean(axis=0)
    js = np.zeros(len(m.sizes))
    for p in probs:
        mask = p > 0
        js += np.bincount(m.group[mask], weights=0.5 * p[mask] * np.log2(p[mask] / mid[mask]),
                          minlength=len(m.sizes))
    if not ok.any():
        raise ValueError("No training support in both tasks")
    median = float(np.median(js[ok]))
    high = ok & (js > median)
    if not high.any():
        raise ValueError("No groups above the median")
    return ok, high, median


def run(directory, m, i, contract):
    def encode(split):
        return AF.encode(AF.read_requests(directory / (split + ".jsonl"), split), m)
    fitted = CO.cached_fit(encode("train"), encode("validation"), m)
    ok, high, median = selection(fitted, m)
    audit = encode("audit")
    user_ids = {row["user_hash"] for row in audit["rows"]}
    req, item = audit["requests"], audit["items"]
    task = audit["request_roles"][req]
    ratio = (fitted["aware"]["probabilities"][task, item] /
             fitted["blind"]["probabilities"][task, item])
    gain = audit["weights"] * np.log(ratio)

    def gain_for(mask):
        return np.bincount(req, weights=gain * mask[m.group[item]], minlength=len(audit["rows"]))

    full = gain_for(np.ones(len(ok)))
    np.testing.assert_allclose(full, CO.delta(audit, fitted), atol=1e-12)
    policy = gain_for(high)
    expected = (high.sum() / ok.sum()) * gain_for(ok)
    diff = policy - expected
    bootstrap = CO.boot(audit, [diff], contract["bootstrap_draws"], contract["seed"] + i,
                        contract["interval_family_endpoints"], user_ids)
    reach = reach_by_request(zip(req, m.group[item]), set(np.flatnonzero(ok)),
                             set(np.flatnonzero(high)))
    if sum(reach["requests_by_eligible_count"].values()) != len(full):
        raise ValueError("Request count mismatch")
    return dict(reach=reach, available_groups=int(ok.sum()), high_groups=int(high.sum()),
                median_train_jsd=median, scored_requests=len(full), users=len(user_ids),
                always_conditioned_gain=CO.rolemean(full, audit),
                policy_gain=CO.rolemean(policy, audit),
                random_expected_gain=CO.rolemean(expected, audit),
                selective_minus_random=CO.rolemean(diff, audit),
                bootstrap_selective_minus_random=bootstrap)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("first", "additional", "out"):
        ap.add_argument("--" + k, type=Path, required=True)
    args = ap.parse_args()
    contract = json.loads((ROOT / "analysis/cohort_sensitivity/INPUTS.json").read_text())
    dirs = {"first": args.first, "additional": args.additional}
    CO.check_bindings(dirs, contract)
    ids = set(map(str, json.loads((ROOT / "data/native_exports/cohort.json").read_text())))
    mapping = AF.Mapping.from_spec(dict(name="gensar_shared2", depth=2,
        path=str(ROOT / "data/native_exports/native_maps/gensar_semantic.csv")), ids)
    results = {name: run(path, mapping, i, contract) for i, (name, path) in enumerate(dirs.items())}
    with args.out.open("x") as stream:
        json.dump(results, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
