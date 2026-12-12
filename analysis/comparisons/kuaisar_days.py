"""Event-level sensitivity on the two full days after the KuaiSAR feature cutoff."""
import argparse
import csv
import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.csv as pacsv

from eligibility import ROOT, co, af


def at(day, hour=0):
    utc8 = timezone(timedelta(hours=8))
    return datetime(2023, 5, day, hour, tzinfo=utc8).timestamp() * 1000


def events(folder, catalog):
    ids = np.array(sorted(catalog), dtype=np.int64)
    parts = []
    for task, path, stamp in (("search", "src_inter.csv", "search_session_timestamp"),
                              ("rec", "rec_inter.csv", "timestamp")):
        types = {"item_id": pa.int64(), "user_id": pa.int64(), stamp: pa.float64()}
        stream = pacsv.open_csv(folder / path,
            read_options=pacsv.ReadOptions(use_threads=False, block_size=8000000),
            convert_options=pacsv.ConvertOptions(include_columns=list(types), column_types=types))
        for batch in stream:
            if any(col.null_count for col in batch.columns):
                raise ValueError("Missing item, user or time")
            item, user, time = [col.to_numpy() for col in batch.columns]
            keep = (ids[np.searchsorted(ids, item).clip(0, len(ids)-1)] == item) & (time < at(31))
            parts.append((item[keep], user[keep], time[keep],
                          np.full(keep.sum(), af.ROLES.index(task), dtype=np.int8)))
    return [np.concatenate(col) for col in zip(*parts)]


def restrict(folder):
    with gzip.open(ROOT / "data/adapted_maps/kuaisar_rq_vae.csv.gz", "rt") as f:
        catalog = {int(row["item_id"]): row["sid"] for row in csv.DictReader(f)}
    item, user, time, role = events(folder, catalog)
    earlier = time < at(28, 20)
    seen = [set(item[earlier & (role == r)]) for r in (0, 1)]
    m = af.Mapping("rq", {int(i): catalog[i] for i in seen[0] & seen[1]})
    ids = np.array(m.items, dtype=np.int64)
    index = np.searchsorted(ids, item).clip(0, len(ids)-1)
    allowed = (ids[index] == item) & m.collision[index]

    def encode(start, end):
        inside = (time >= start) & (time < end)
        keep = inside & allowed
        n = int(keep.sum())
        return dict(items=index[keep], weights=np.ones(n), requests=np.arange(n),
                    rows=range(n), request_roles=role[keep], users=user[keep],
                    mapped=np.bincount(role[inside], minlength=2).tolist())
    return m, encode


def refit(tr, m, choices):
    counts, totals = af.count_training(tr, m)
    c = counts
    b, a = choices["blind"], choices["aware"]
    if b["kind"] == "balanced":
        c = c * (c.sum() / (2 * c.sum(axis=1)))[:, None]
    pool = np.vstack([af.categorical(c.sum(axis=0), m, b["alpha"])] * 2)
    if a["kind"] == "separate":
        aware = np.vstack([af.categorical(x, m, a["alpha"]) for x in counts])
    elif a["kind"] == "shrinkage":
        aware = (counts + a["beta"] * pool) / (totals[:, m.group] + a["beta"])
    elif a["kind"] == "fallback":
        aware = pool
    else:
        raise ValueError(a)
    for p in (pool, aware):
        af.verify_probabilities(p, m)
    return dict(blind=dict(probabilities=pool), aware=dict(probabilities=aware))


def sizes(en):
    return {task: dict(mapped=en["mapped"][r], scored=int((en["request_roles"] == r).sum()))
            for r, task in enumerate(af.ROLES)}


def run(folder):
    m, encode = restrict(folder)
    train = encode(0, at(28, 20))
    tune = encode(at(28, 20), at(29))
    fit = co.cached_fit(train, tune, m)
    choices = co.meta(fit)
    check = refit(train, m, choices)
    for kind in ("blind", "aware"):
        np.testing.assert_allclose(fit[kind]["probabilities"], check[kind]["probabilities"])
    days = {}
    for day in (29, 30):
        f = refit(encode(0, at(day)), m, choices)
        en = encode(at(day), at(day+1))
        en["rows"] = [{"user_hash": int(u)} for u in en["users"]]
        gain = co.delta(en, f)
        boot = co.boot(en, [gain], 10000, 12130 + day - 29, 2, set(en["users"]))
        loss = co.rolemean(af.request_losses(en, f["blind"]["probabilities"]), en)
        days[f"2023-05-{day}"] = dict(events=sizes(en), pool=loss, gain=co.rolemean(gain, en),
                                        bootstrap=boot)
    return dict(eligible_items=len(m.items), shared_items=int(m.collision.sum()),
                shared_groups=int((m.sizes > 1).sum()), tune_events=sizes(tune), choices=choices,
                unit="logged row", days=days)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(run(parser.parse_args().directory), sort_keys=True, indent=2, allow_nan=False))
