"""Trace the fixed KuaiSAR group back to the features used by the adapter."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

import matched_rq as rq

FIELDS = ["item_type", "upload_type", "first_level_category_id", "second_level_category_id",
          "third_level_category_id", "fourth_level_category_id"]


def features(values):
    vec = np.zeros(64, dtype=np.float32)
    for pos, (name, value) in enumerate(zip(FIELDS, values)):
        if value in ("", "nan", "NaN", "NA", "NULL", "null"):
            continue
        if pos >= 2:
            value = str(int(float(value)))
        feature = "kuaisar:catalog:" + name + ":" + value
        digest = hashlib.blake2b(feature.encode(), digest_size=16).digest()
        index = int.from_bytes(digest[:8], "little") % len(vec)
        sign = 1 if int.from_bytes(digest[8:], "little") % 2 == 0 else -1
        vec[index] += np.float32(sign * (0.35 if pos < 2 else 0.50))
    return vec / np.linalg.norm(vec)


def run(provider, counts):
    mp = rq.mapping("kuaisar", "resid_gaoq")
    groups = defaultdict(list)
    for key, code in mp.items():
        groups[code].append(key)
    fixed = json.loads((rq.ROOT / "reports/v2/fixed_275_case.json").read_text())
    cases = [sorted(v, key=int) for v in groups.values() if len(v) == fixed["group_size"]]
    ids, = [v for v in cases if hashlib.sha256("".join(i + "\n" for i in v).encode()).hexdigest()
            == fixed["membership_sha256"]]
    members = set(ids)
    support = rq.kuai_support(provider, set(mp))
    zero = sum(support[x] == 0 for x in members)
    if zero != len(ids):
        raise ValueError("The metadata-only reconstruction requires zero training observations")
    meta = {}
    with (provider / "item_features.csv").open() as stream:
        reader = csv.reader(stream)
        header = next(reader)
        item = header.index("item_id")
        cols = [header.index(c) for c in FIELDS]
        for row in reader:
            if row and row[item] in members:
                meta.setdefault(row[item], tuple(row[i] for i in cols))
            if len(meta) == len(members):
                break
    assert set(meta) == members
    vec = np.array([features(meta[i]) for i in ids])
    assert np.isfinite(vec).all()
    all_ids = sorted(mp)
    s, r = rq.counts(counts, "kuaisar", all_ids)
    g = rq.codes(mp[i] for i in all_ids)
    sizes = np.bincount(g)
    js = rq.POP.group_stats(s, r, g, sizes)["jsd"]
    mask = np.array([x in members for x in all_ids])
    group, = set(g[mask])
    c = np.stack([s[mask], r[mask]])
    assert list(c.sum(axis=1)) == [fixed["support_sums"][k] for k in ("search", "rec")]
    leaders = np.argmax(c, axis=1)
    assert all(np.sum(x == x.max()) == 1 for x in c) and len(set(leaders)) == 2
    prob = c / c.sum(axis=1, keepdims=True)
    terms = (prob * np.log2(prob / prob.mean(axis=0))).sum(axis=0) / 2
    assert abs(terms.sum() - js[group]) < 1e-12
    return dict(members=len(ids), absent_in_training=int(zero), distinct_catalog_rows=len(set(meta.values())),
                unique_vectors=len(np.unique(vec, axis=0)), dimensions=vec.shape[1],
                collision_groups=int((sizes >= 2).sum()),
                all_zero_support_groups=sum(len(v) >= 2 and all(support[i] == 0 for i in v)
                                            for v in groups.values()),
                group_jsd_bits=float(js[group]), rank=int(1 + (js > js[group]).sum()),
                search_and_rec_counts=c.sum(axis=1).tolist(), leader_counts_by_task=c[:, leaders].tolist(),
                leaders_jsd_bits=terms[leaders].tolist(),
                other_items_fraction=float(1 - terms[leaders].sum() / js[group])), vec


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("provider", "counts", "out"):
        ap.add_argument("--" + key, type=Path, required=True)
    args = ap.parse_args()
    result, _ = run(args.provider, args.counts)
    with args.out.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
