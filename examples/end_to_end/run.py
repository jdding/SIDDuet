"""Join historical exposure counts to fixed code beams and compare clicked-item ranks."""

import argparse
import csv
import json
import runpy
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
maps = runpy.run_path(str(ROOT / "scripts/sid_map_io.py"))
scorer = runpy.run_path(str(ROOT / "analysis/comparisons/joint_scores.py"))
TASKS = ("search", "rec")


def read_map(path):
    """Accept the native two-column export only for this single-catalog example."""
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, [])
        if sorted(header) == ["item_id", "sid"]:
            item_col, sid_col = header.index("item_id"), header.index("sid")
            items = {}
            for row in reader:
                if len(row) != 2:
                    raise ValueError(f"map.csv row {reader.line_num}: check column count")
                item = row[item_col]
                if not item.strip():
                    raise ValueError(f"map.csv row {reader.line_num}: blank item_id")
                if item in items:
                    raise ValueError(f"duplicate SID map item: {item}")
                items[item] = maps["canonical_sid"](row[sid_col])
            if not items:
                raise ValueError("map.csv needs at least one item")
            return None, items

    mapping = maps["load_sid_map"](path)
    datasets = {dataset for dataset, _ in mapping}
    if len(datasets) != 1:
        raise ValueError("Use one dataset in map.csv")
    return datasets.pop(), {item: sid for (_, item), sid in mapping.items()}


def historical_counts(path, dataset, mapping):
    counts = {task: Counter() for task in TASKS}
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, [])
        needed = ("dataset", "item_id", "role", "count")
        if len(set(header)) != len(header) or not set(needed).issubset(header):
            raise ValueError("counts.csv requires unique dataset, item_id, role and count columns")
        for fields in reader:
            if len(fields) != len(header):
                raise ValueError(f"counts.csv row {reader.line_num}: check column count")
            row = dict(zip(header, fields))
            if not row["dataset"].strip():
                raise ValueError(f"counts.csv row {reader.line_num}: blank dataset")
            if dataset is None:
                dataset = row["dataset"]
            if row["dataset"] != dataset:
                raise ValueError(f"counts.csv row {reader.line_num}: use one dataset matching map.csv")
            if row["item_id"] not in mapping:
                raise ValueError(f"counts.csv row {reader.line_num}: item missing from map.csv")
            if row["role"] not in TASKS or not row["count"].isdecimal():
                raise ValueError(
                    f"counts.csv row {reader.line_num}: use search/rec and integer >= 0"
                )
            counts[row["role"]][row["item_id"]] += int(row["count"])
    if not any(counts.values()):
        raise ValueError("counts.csv needs at least one observation row")
    return counts


def member_shares(folder):
    dataset, mapping = read_map(folder / "map.csv")
    counts = historical_counts(folder / "counts.csv", dataset, mapping)
    groups = defaultdict(list)
    for item, sid in mapping.items():
        groups[sid].append(item)

    # One pseudo-observation per code, uniform for pooling and pooled for each task.
    shares = {task: {} for task in TASKS}
    for sid, items in groups.items():
        totals = {task: sum(counts[task][i] for i in items) for task in TASKS}
        pool_total = sum(totals.values()) + 1
        pooled = {
            i: (counts["search"][i] + counts["rec"][i] + 1 / len(items)) / pool_total for i in items
        }
        for task in TASKS:
            shares[task][sid] = [
                dict(id=i, pool=pooled[i], task=(counts[task][i] + pooled[i]) / (totals[task] + 1))
                for i in items
            ]
    return shares


def join_clicks(handle, shares, export):
    for number, row in enumerate(scorer["_requests"](handle), 1):
        if not isinstance(row, dict) or row.get("task") not in TASKS:
            raise ValueError(f"Row {number}: expected task search or rec")
        if not isinstance(row.get("target"), str) or not row["target"].strip():
            raise ValueError(f"Row {number}: use a string target matching the CSV ID type")
        if not isinstance(row.get("codes"), list):
            raise ValueError(f"Row {number}: expected a codes array")
        beam = []
        for code in row["codes"]:
            if not isinstance(code, dict) or "logp" not in code or "members" in code:
                raise ValueError(f"Row {number}: supply each code with id and logp only")
            try:
                sid = maps["canonical_sid"](code.get("id"))
            except ValueError as exc:
                raise ValueError(f"Row {number}: {exc}") from None
            if sid not in shares[row["task"]]:
                raise ValueError(f"Row {number}: candidate code missing from map.csv")
            beam.append(dict(id=sid, logp=code["logp"], members=shares[row["task"]][sid]))
        joined = dict(task=row["task"], target=row["target"], codes=beam)
        yield joined
        if export is not None:
            print(json.dumps(joined, allow_nan=False), file=export)


def compare(folder, k, export_path):
    shares = member_shares(folder)
    with (folder / "clicks.jsonl").open(encoding="utf-8") as handle:
        if export_path is None:
            return scorer["evaluate"](join_clicks(handle, shares, None), k)
        # Validate every click before creating a new file; keep large exports off the heap.
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as buffer:
            result = scorer["evaluate"](join_clicks(handle, shares, buffer), k)
            buffer.seek(0)
            with export_path.open("x", encoding="utf-8") as output:
                try:
                    shutil.copyfileobj(buffer, output)
                    output.flush()
                except BaseException:
                    export_path.unlink()
                    raise
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=HERE, help="Folder with counts.csv, map.csv and clicks.jsonl"
    )
    parser.add_argument("--k", type=int, default=1, help="Rank cutoff (default 1)")
    parser.add_argument("--export", type=Path, help="New local JSONL file for sidduet joint-scores")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("Use a positive cutoff")
    try:
        results = compare(args.input, args.k, args.export)
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))

    print(f"Fixed candidate codes | Hit@{args.k} and NDCG@{args.k} | pooled -> task-specific")
    for task, result in results.items():
        hit = result[f"hit@{args.k}"]
        ndcg = result[f"ndcg@{args.k}"]
        change = result["target_changes"]
        print(
            f"{task:<6} | click rows {result['requests']} | targets in beam {result['target_in_beam']}"
            f" | empty beams {result['empty_beams']} | Hit {hit['pool']:.4f} -> {hit['task']:.4f} "
            f"| NDCG {ndcg['pool']:.4f} -> {ndcg['task']:.4f} "
            f"| Hit up {change['hit_up']}, down {change['hit_down']}"
        )


if __name__ == "__main__":
    main()
