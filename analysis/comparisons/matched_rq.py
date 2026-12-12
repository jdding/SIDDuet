"""Recompute the matched RQ comparison from local provider data and SIDDuet maps."""
import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "population", ROOT / "analysis/diagnostic_extension_20261019/code/population_analysis.py")
POP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POP)
DRAWS = 1999
FAMILIES = ("rq_vae", "content_rq")


def mapping(dataset, family):
    name = ROOT / "data/adapted_maps" / (dataset + "_" + family + ".csv.gz")
    with gzip.open(name, "rt", encoding="utf-8-sig", newline="") as stream:
        entries = [(r["item_id"], r["sid"]) for r in csv.DictReader(stream)]
    assert len(dict(entries)) == len(entries)
    return dict(entries)


def kuai_support(provider, members):
    # R068 used all recommendation impressions in the paired catalog through its 80th percentile.
    times, keys = [], []
    with (provider / "rec_inter.csv").open() as stream:
        data = csv.reader(stream)
        header = next(data)
        user, item, stamp = (header.index(k) for k in ("user_id", "item_id", "timestamp"))
        for row in data:
            if row and row[user] and row[item] in members and row[stamp]:
                times.append(float(row[stamp]))
                keys.append(row[item])
    cutoff = np.quantile(times, 0.80)
    return Counter(i for i, t in zip(keys, times) if t <= cutoff)


def qilin_support(provider, members):
    import pyarrow.parquet as pq
    data = pq.ParquetFile(provider / "recommendation_train/train-00000-of-00001.parquet")
    out = Counter()
    for batch in data.iter_batches(batch_size=2048, columns=["rec_result_details_with_idx"]):
        for details in batch.column(0).to_pylist():
            for detail in details or []:
                if detail and detail.get("note_idx") is not None:
                    key = str(int(detail["note_idx"]))
                    if key in members:
                        out[key] += 1
    return out


def load_support(args, ids):
    if args.support_csv is not None:
        with args.support_csv.open() as stream:
            support = {v["raw_item_id"]: int(v["behavior_support_train"]) for v in csv.DictReader(stream)}
        assert set(support) == set(ids)
    else:
        support = (kuai_support if args.dataset == "kuaisar" else qilin_support)(
            args.provider, set(ids))
    return np.asarray([support[k] for k in ids], dtype=np.int64)


def counts(path, dataset, ids):
    index = {key: j for j, key in enumerate(ids)}
    c = np.zeros((2, len(ids)), dtype=np.int64)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        assert next(reader) == ["dataset", "item_id", "role", "label", "count"]
        for ds, key, role, _, n in reader:
            if ds == dataset and key in index:
                if role not in ("search", "rec"):
                    raise ValueError("Invalid task name")
                c[int(role == "rec"), index[key]] += int(n)
    assert np.all(c > 0)
    return c


def codes(keys):
    lookup = {}
    return np.array([lookup.setdefault(key, len(lookup)) for key in keys], dtype=np.int64)


def common_core(groups):
    keep = np.ones(len(groups[0]), dtype=bool)
    trace = [int(keep.sum())]
    while keep.any():
        ok = [np.bincount(g[keep], minlength=int(g.max()) + 1)[g] >= 2 for g in groups]
        updated = keep & ok[0] & ok[1]
        if np.array_equal(updated, keep):
            return keep, trace
        keep = updated
        trace.append(int(keep.sum()))
    return keep, trace


def view(group, support):
    g = codes(group)
    n = np.bincount(g)
    mu = np.bincount(g, weights=support) / n
    bins = np.array([np.floor(np.log2(n[g])), np.floor(np.log2(1 + mu[g]))], dtype=int)
    return g, n, mu, bins


def group_weights(v, focal):
    g, n, mu, _ = v
    weight = np.bincount(g[focal], minlength=len(n))
    w = np.stack((weight / weight.sum(), n / n.sum(), np.full(len(n), 1 / len(n))))
    assert np.allclose(w.sum(axis=1), 1)
    return w, dict(groups=len(n), represented_groups=int((weight > 0).sum()),
                   mean_focal_size=float(w[0] @ n), mean_focal_support=float(w[0] @ mu))


def run(args):
    maps = [mapping(args.dataset, family) for family in FAMILIES]
    assert maps[0].keys() == maps[1].keys()
    ids = sorted(maps[0])
    train = load_support(args, ids)
    raw = counts(args.counts, args.dataset, ids)
    groups = [codes(mp[i] for i in ids) for mp in maps]
    keep, trace = common_core(groups)
    out = dict(dataset=args.dataset, catalog=len(ids), core_trace=trace,
               collision_items=[int((np.bincount(g)[g] >= 2).sum()) for g in groups],
               positive_train_support=int((train > 0).sum()),
               support_digest=hashlib.sha256(train.astype("<i8").tobytes()).hexdigest(),
               full_group_jsd=[float(POP.group_stats(*raw, g, np.bincount(g))["jsd"][np.bincount(g)>=2].mean()) for g in groups])
    if not keep.any():
        return dict(out, status="insufficient_overlap")
    support = train[keep]
    s, r = raw[:, keep]
    views = [view(g[keep], support) for g in groups]
    focal = (views[0][3] == views[1][3]).all(axis=0)
    out["focal_items"] = int(focal.sum())
    if not focal.any():
        return dict(out, status="insufficient_overlap")
    pairs = [group_weights(v, focal) for v in views]
    out["balance"] = {name: pair[1] for name, pair in zip(FAMILIES, pairs)}
    assert all(min(v[1]) >= 2 for v in views)
    adequate = focal.sum() >= 100 and min(a[1]["represented_groups"] for a in pairs) >= 30

    def evaluate(x, y):
        return np.array([w @ POP.group_stats(x, y, g, n)["jsd"]
                         for (g, n, _, _), (w, _) in zip(views, pairs)])

    obs = evaluate(s, r)
    out["references"] = {}
    for ref in ("exact", "exact_and_support"):
        strata = (s + r) if ref == "exact" else codes(zip(s + r, np.floor(np.log2(1 + support)).astype(int)))
        _, keys, freq = np.unique(strata, return_inverse=True, return_counts=True)
        keys = keys.ravel()
        order = np.argsort(keys, kind="stable")
        permutable = int(freq[freq > 1].sum())
        seed = hashlib.sha256(("20261212/" + args.dataset + "/" + ref).encode()).digest()
        rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed, "big")))
        null = np.empty((DRAWS, 2, 3))
        perm = np.empty_like(order)
        for j in range(DRAWS):
            # Uniform ordering within each stratum. Reuse this draw for both maps.
            perm[order] = np.lexsort((rng.random(len(keys)), keys))
            assert np.array_equal(keys, keys[perm])
            null[j] = evaluate(s[perm], r[perm])
        means = null.mean(axis=0)
        summary = dict(permutable_items=permutable, strata=len(freq), draws=DRAWS,
                       seed_sha256=seed.hex(), metrics={})
        for k, target in enumerate(("matched_items", "core_items", "core_groups")):
            m = {name: dict(observed=float(obs[i,k]), reference=float(means[i,k]),
                 shortfall_bits=float(means[i,k] - obs[i,k]),
                 below_percent=float(100 * (1 - obs[i,k] / means[i,k])) if means[i,k] else None)
                 for i, name in enumerate(FAMILIES)}
            paired = (null[:,0,k] - obs[0,k]) - (null[:,1,k] - obs[1,k])
            m["paired_shortfall_difference_bits"] = float(paired.mean())
            m["reference_mean_mc_se_bits"] = float(paired.std(ddof=1) / np.sqrt(DRAWS))
            summary["metrics"][target] = m
        out["references"][ref] = summary
        adequate = adequate and permutable > 0
    return dict(out, status="descriptive" if adequate else "insufficient_overlap")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["kuaisar", "qilin"], required=True)
    parser.add_argument("--counts", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--support-csv", type=Path)
    source.add_argument("--provider", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = run(args)
    with args.out.open("x") as f:
        json.dump(results, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
