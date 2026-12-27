"""Separate changes in request coverage, catalog support and smoothing on a fixed SID map."""
import argparse
import csv
import gzip
import importlib.util
import json
import shutil
import tempfile
import zlib
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The replay module imports NumPy too. Keep --help available without either.
if importlib.util.find_spec("numpy") is not None:
    import numpy as np

    spec = importlib.util.spec_from_file_location("cohort", ROOT / "analysis/cohort_sensitivity/replay.py")
    co = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(co)
    af = co.af
else:
    np = co = af = None
SPLITS = ("train", "validation", "audit")
STEPS = ("A", "B", "C", "D")


def inputs(folder):
    data = {}
    seen = set()
    for split in SPLITS:
        rows = af.read_requests(folder / (split + ".jsonl"), split)
        if not rows:
            raise ValueError("Empty " + split)
        for row in rows:
            key = row["request_hash"]
            if not isinstance(key, str) or not key or key in seen:
                raise ValueError("Use globally unique nonempty string request hashes")
            if not isinstance(row["user_hash"], str):
                raise ValueError("Use string user hashes")
            seen.add(key)
        data[split] = rows
    if max(r["timestamp_end"] for r in data["train"]) >= min(
        r["timestamp_start"] for s in SPLITS[1:] for r in data[s]
    ):
        raise ValueError("Training must end before validation and audit")
    va, test = ({r["user_hash"] for r in data[s]} for s in SPLITS[1:])
    if va & test:
        raise ValueError("Validation and audit users must be disjoint")
    return data


def lock(fit, mapping, rules):
    """Rebuild both distributions from restricted counts with the original strengths."""
    counts, totals = fit["counts"], fit["totals"]
    b, a = rules["blind"], rules["aware"]
    c = counts
    if b["kind"] == "balanced":
        mass = c.sum(axis=1)
        if np.any(mass <= 0):
            raise ValueError("Both training roles need positive mass for balanced pooling")
        c = c * (mass.sum() / (2 * mass))[:, None]
    pool = np.vstack([af.categorical(c.sum(axis=0), mapping, b["alpha"])] * 2)
    if a["kind"] == "shrinkage":
        task = (counts + a["beta"] * pool) / (totals[:, mapping.group] + a["beta"])
    elif a["kind"] == "separate":
        task = np.vstack([af.categorical(x, mapping, a["alpha"]) for x in counts])
    elif a["kind"] == "fallback":
        task = pool
    else:
        raise ValueError("Unsupported estimator")
    for probs in (pool, task):
        af.verify_probabilities(probs, mapping)
    return dict(blind=dict(probabilities=pool), aware=dict(probabilities=task))


def paired(stages, draws, seed, windows):
    """A common bootstrap multiplicity for each audit user across both tasks and all stages."""
    users = sorted({r["user_hash"] for r in stages[0][0]["rows"]})
    uid = {u: i for i, u in enumerate(users)}
    stats = np.zeros((len(users), 4, 2, 2))
    report = {}
    for j, (en, losses, items) in enumerate(stages):
        row = report[STEPS[j]] = {"items": items}
        for i, role in enumerate(af.ROLES):
            keep = en["request_roles"] == i
            if not np.any(keep):
                raise ValueError("Both tasks need scored audit requests under both rules")
            p, t = losses[:, keep].mean(axis=1)
            row[role] = dict(n=int(keep.sum()), pool=float(p), task=float(t), gain=float(p - t))
        row["gap"] = row["search"]["gain"] - row["rec"]["gain"]
        for r, role, value in zip(en["rows"], en["request_roles"], losses[0] - losses[1]):
            stats[uid[r["user_hash"]], j, role] += [value, 1]
    rng = np.random.default_rng(seed)
    samples = []
    batch = max(1, min(128, 2000000 // len(users)))
    for first in range(0, draws, batch):
        weights = np.array([np.bincount(rng.integers(len(users), size=len(users)), minlength=len(users))
                            for _ in range(min(batch, draws - first))])
        sums = (weights @ stats.reshape(len(users), -1)).reshape(len(weights), 4, 2, 2)
        ok = sums[(sums[..., 1] > 0).all(axis=(1, 2))]
        gains = ok[..., 0] / ok[..., 1]
        samples.append(gains[:, :, 0] - gains[:, :, 1])
    gap = np.concatenate(samples)
    if len(gap) < .99 * draws:
        raise ValueError("Too few usable user draws. Check support for both tasks")
    contrasts = {}
    for lo, hi, family in [("A", "D", windows), ("A", "C", 2*windows), ("C", "D", 2*windows)]:
        x = gap[:, STEPS.index(hi)] - gap[:, STEPS.index(lo)]
        tail = .025 / family
        contrasts[hi + "-" + lo] = dict(change=report[hi]["gap"] - report[lo]["gap"],
            factor=family, family95=np.quantile(x, [tail, 1-tail]).tolist())
    return dict(stages=report, contrasts=contrasts, bootstrap=dict(draws=draws, valid=len(gap),
                seed=seed, users=len(users), unit="user", fixed_fits=True, windows=windows))


@contextmanager
def readable_map(path):
    """Pass plain CSVs to the frozen reader, decompressing gzip exports once."""
    path = Path(path)
    if path.suffix.lower() != ".gz":
        yield path
        return
    with tempfile.TemporaryDirectory(prefix="sidduet-map-") as folder:
        plain = Path(folder) / "map.csv"
        try:
            with gzip.open(path, "rb") as source, plain.open("xb") as target:
                shutil.copyfileobj(source, target)
        except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
            raise ValueError(
                "Cannot decompress the SID map. Supply a valid .csv.gz or a plain .csv file."
            ) from exc
        yield plain


def load_map(spec, universe=None):
    """Translate malformed CSV fields at the boundary of the frozen map reader."""
    try:
        return af.Mapping.from_spec(spec, universe)
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(
            "Check the SID map. Each row needs item_id and sid, with sid encoded "
            "as a nonempty JSON token list."
        ) from exc


def analyze(folder, path, depth=None, draws=10000, seed=12121, windows=1):
    if min(draws, windows) < 1 or (depth is not None and depth < 1):
        raise ValueError("Use positive draws, window count and depth")
    with readable_map(path) as csv_path:
        spec = dict(name="supplied", path=str(csv_path), depth=depth)
        m = load_map(spec)
        data = inputs(folder)
        keep = co.eligible_items(data["train"], m.items)
        if not keep:
            raise ValueError("No mapped items seen in both training tasks")
        sub = load_map(spec, keep)

    def fit(view, kinds=None):
        if not view.collision.any():
            raise ValueError("No shared codes under one of the eligibility rules")
        tr, va = [af.encode(data[s], view) for s in SPLITS[:2]]
        return co.cached_fit(tr, va, view, kinds=kinds)
    f = fit(m)
    names = ("blind", "aware")
    kinds = tuple(f[z]["kind"] for z in names)
    g = fit(sub, kinds)
    def loss(en, model):
        return np.stack([af.request_losses(en, model[z]["probabilities"]) for z in names])
    full, restricted = [af.encode(data["audit"], view) for view in (m, sub)]
    score = loss(full, f)
    ids = {r["request_hash"]: j for j, r in enumerate(full["rows"])}
    common = [ids[r["request_hash"]] for r in restricted["rows"]]
    stages = [(full, score, len(m.items)), (restricted, score[:, common], len(m.items)),
              (restricted, loss(restricted, lock(g, sub, f)), len(sub.items)),
              (restricted, loss(restricted, g), len(sub.items))]
    result = paired(stages, draws, seed, windows)
    result.update(schema="sidduet.catalog.v1", depth=depth, catalog_validation=co.meta(f),
                  restricted_validation=co.meta(g), full_coverage=full["coverage"],
                  restricted_coverage=restricted["coverage"], grid=list(af.GRID),
                  unit="nats per scored request", gap="search gain minus recommendation gain")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Directory with train, validation and audit JSONL")
    parser.add_argument("--map", type=Path, required=True, help="CSV or CSV.gz with item_id and sid (JSON token list)")
    parser.add_argument("--depth", type=int, help="Use this many leading tokens (default: full code)")
    parser.add_argument("--draws", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=12121)
    parser.add_argument("--windows", type=int, default=1, help="Number of windows in the comparison family")
    parser.add_argument("--out", type=Path, required=True, help="New directory for aggregate JSON and CSV")
    args = parser.parse_args()
    if np is None:
        parser.error("This command needs NumPy. Run: python -m pip install -e '.[calibration]'")
    try:
        if args.out.exists():
            parser.error("Choose a new output directory")
        res = analyze(args.input, args.map, args.depth, args.draws, args.seed, args.windows)
        args.out.mkdir(parents=True, exist_ok=False)
    except (OSError, EOFError, ValueError, csv.Error, KeyError) as exc:
        parser.error(str(exc))
    (args.out / "comparison.json").write_text(json.dumps(res, indent=2, allow_nan=False) + "\n")
    with (args.out / "stages.csv").open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["stage", "items", "role", "requests", "pool", "task", "gain", "gap"])
        for name, s in res["stages"].items():
            for role in af.ROLES:
                w.writerow([name, s["items"], role, *[s[role][k] for k in ("n","pool","task","gain")], s["gap"]])
    print((args.out / "stages.csv").read_text(), end="")


if __name__ == "__main__":
    main()
