"""Check published aggregates without provider data."""
import argparse
from collections import Counter
from itertools import groupby
from pathlib import Path
from statistics import fmean
import json
import math


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/comparisons"
VERSION = "0.6.2"


def expected_reach(histogram, n, k):
    """Sum hit probabilities for uniform selection of k distinct groups from n."""
    if not 0 <= k <= n:
        raise ValueError("Invalid group budget")
    terms = []
    for key, count in histogram.items():
        m = int(key)
        if not 0 <= m <= n or count < 0:
            raise ValueError("Invalid number of eligible groups or requests")
        # P(no hit) = C(n-m, k)/C(n, k). Use its equivalent short product.
        miss = 0.0 if m > n - k else math.prod((n - k - j) / (n - j) for j in range(m))
        terms.append(count * (1.0 - miss))
    return math.fsum(terms)


def reach_by_request(request_groups, eligible, selected):
    """Input is sorted by request. Multiple members of the same group count once."""
    if not selected <= eligible:
        raise ValueError("Selected groups must be eligible")
    hist, hit = Counter(), Counter()
    last = None
    for req, pairs in groupby(request_groups, key=lambda row: row[0]):
        if last is not None and req <= last:
            raise ValueError("Input must be sorted by request")
        last = req
        groups = {int(group) for _, group in pairs} & eligible
        m = len(groups)
        hist[str(m)] += 1
        if groups & selected:
            hit[str(m)] += 1
    return {"requests_by_eligible_count": dict(hist), "hits_by_eligible_count": dict(hit),
            "high_reach": sum(hit.values()),
            "random_expected_reach": expected_reach(hist, len(eligible), len(selected))}


def check(ok, label):
    if not ok:
        raise ValueError("Inconsistent aggregates for " + label)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def weighting():
    results = load(ROOT / "reports/diagnostics_mc1999_20261020/MC1999_RESULTS.json")["results"]
    grid, = [r for r in results if r["dataset"] == "kuaisar"
             and r["mapping_family"] == "grid" and r["reference"] == "exact"]
    raw = grid["observed"]
    totals = raw["all_collision_groups"]
    ref = grid["summaries"]["all_collision_groups"]
    draws = load(REPORT / "grid_leader_draws.json")
    check(grid["seed"] == draws["seed"] and draws["key"] == "exact/kuaisar/grid", "draw identity")
    modes = {}
    for mode in ("equal_group", "item_weighted", "observation_weighted"):
        key = mode + "_disjoint"
        values = draws["means"][key]
        observed = totals["means"][key]
        mean = fmean(values)
        check(len(values) == ref[key]["draws"] == 1999 and
              math.isclose(mean, ref[key]["mean"], abs_tol=1e-13), key)
        if mode == "equal_group":
            check(math.isclose(totals["disjoint_argmax_groups"] / totals["groups"], observed), key)
        tail = min(sum(x <= observed for x in values), sum(x >= observed for x in values))
        js_key = mode + "_jsd"
        modes[mode] = dict(observed=observed, exact=mean,
                           two_sided_p=min(1, 2 * (1 + tail) / (1 + len(values))),
                           jsd=totals["means"][js_key], exact_jsd=ref[js_key]["mean"])
    small = [raw[k] for k in ("size:2", "size:3-5")]
    n = sum(x["groups"] for x in small)
    expected = math.fsum(raw[k]["groups"] * grid["summaries"][k]["equal_group_disjoint"]["mean"]
                         for k in ("size:2", "size:3-5")) / n
    return dict(modes=modes, small_groups=n,
                small_observed=sum(x["disjoint_argmax_groups"] for x in small) / n,
                small_exact=expected,
                groups=totals["groups"], small_items=sum(x["items"] for x in small),
                items=totals["items"])


def forecasts():
    selection = load(REPORT / "selection.json")
    windows = {}
    for name in ("first", "additional"):
        w = selection[name]
        reach = w["reach"]
        hist, hits = reach["requests_by_eligible_count"], reach["hits_by_eligible_count"]
        check(sum(hist.values()) == w["scored_requests"], "request count")
        check(all(0 <= v <= hist[k] and int(k) > 0 for k, v in hits.items()), "hits")
        expected = expected_reach(hist, w["available_groups"], w["high_groups"])
        check(math.isclose(expected, reach["random_expected_reach"], abs_tol=1e-9)
              and sum(hits.values()) == reach["high_reach"], "reach")
        diff = w["policy_gain"]["macro"] - w["random_expected_gain"]["macro"]
        check(math.isclose(diff, w["selective_minus_random"]["macro"], abs_tol=1e-12), "loss")
        bounds = w["bootstrap_selective_minus_random"]["intervals"][0]["family95"]
        windows[name] = dict(groups=w["high_groups"], eligible=w["available_groups"],
                             requests=w["scored_requests"], high=reach["high_reach"],
                             random=expected,
                             selected_vs_pool_millinat=1000 * w["policy_gain"]["macro"],
                             random_vs_pool_millinat=1000 * w["random_expected_gain"]["macro"],
                             gain_millinat=1000 * diff,
                             ci_millinat=[1000*x for x in bounds])
    return windows


def eligibility():
    runs = load(REPORT / "eligibility.json")
    full = load(REPORT / "selection.json")
    earlier = load(ROOT / "reports/cohort_sensitivity/RESULTS.json")
    for entry in earlier["windows"]:
        name, result = entry["window"], entry["training_only"]
        w = runs[name]
        check(sum(w["requests"][0].values()) == full[name]["scored_requests"], name)
        check(w["items"][1] == result["items"], name + " catalog")
        diffs = []
        for k, gain in enumerate([full[name]["always_conditioned_gain"], result["gain"]]):
            for role in ["search", "rec"]:
                check(math.isclose(w["gain"][k][role], gain[role], abs_tol=1e-12), role)
                check(w["requests"][1][role] ==
                      result["coverage"]["audit"][role]["scored_requests"], role)
            macro = (gain["search"] + gain["rec"]) / 2
            check(all(math.isclose(v, macro, abs_tol=1e-12)
                      for v in [gain["macro"], w["gain"][k]["macro"]]), name + " mean")
            diffs.append(gain["search"] - gain["rec"])
        check(math.isclose(diffs[1] - diffs[0], w["change"], abs_tol=1e-12),
              name + " change in task gap")
    return runs


def daily():
    record = load(REPORT / "kuaisar_days.json")
    for date, d in record["days"].items():
        for metric in ("gain", "pool"):
            m = d[metric]
            check(math.isclose(m["macro"], (m["search"] + m["rec"]) / 2, abs_tol=1e-12), date)
        for role, events in d["events"].items():
            check(0 < events["scored"] <= events["mapped"], date + role)
        d["reduction_percent"] = 100 * d["gain"]["macro"] / d["pool"]["macro"]
        d["scored"] = sum(a["scored"] for a in d["events"].values())
        d["mapped"] = sum(a["mapped"] for a in d["events"].values())
    return record["days"]


def catalog_checks():
    result = {}
    for window, old in (("short", "first"), ("four_hour", "additional")):
        record = load(REPORT / ("catalog_" + window + ".json"))
        previous = load(REPORT / "eligibility.json")[old]
        table = record["stages"]
        for name, row in table.items():
            for role in ["search", "rec"]:
                cell = row[role]
                gain = cell["pool"] - cell["task"]
                check(math.isclose(cell["gain"], gain, abs_tol=1e-12), role)
                if name in ("A","D"):
                    check(math.isclose(previous["gain"][int(name=="D")][role], gain, abs_tol=1e-12), name)
                if name != "A":
                    check(cell["n"] == table["D"][role]["n"], "paired requests")
            gap = row["search"]["gain"] - row["rec"]["gain"]
            check(math.isclose(gap, row["gap"], abs_tol=1e-12), name)
        for key, ci in record["contrasts"].items():
            hi, lo = key.split("-")
            check(math.isclose(table[hi]["gap"] - table[lo]["gap"], ci["change"], abs_tol=1e-12), key)
        result[window] = dict(stages=table, contrasts=record["contrasts"])
    return result


def rank_checks():
    study = load(REPORT / "rank_clicks.json")
    # These are overlapping cuts of the same click rows. Only sum across tasks and days.
    scopes = ("all", "catalog", "shared", "beam", "different_top10", "changed")
    totals_by_scope = Counter()
    for role in ("search", "rec"):
        days = [study["daily"][role + "-" + day] for day in ("29", "30")]
        combined = study["combined"][role]
        for day in days:
            for scope in scopes:
                count = day[scope]["events"]
                check(type(count) is int and count >= 0, f"{role} {scope} events")
            check(day["catalog"]["events"] <= day["all"]["events"], f"{role} catalog")
            check(day["shared"]["events"] <= day["catalog"]["events"], f"{role} shared codes")
            for scope in ("beam", "different_top10"):
                check(day["changed"]["events"] <= day[scope]["events"] <= day["catalog"]["events"],
                      f"{role} {scope} coverage")
        for scope in scopes:
            count = sum(day[scope]["events"] for day in days)
            check(count == combined[scope]["events"], f"{role} daily {scope} count")
            totals_by_scope[scope] += count
        for scope in ("all", "catalog"):
            for metric in ("hit", "ndcg"):
                for side in ("pool", "task"):
                    weighted = math.fsum(day[scope][metric][side] * day[scope]["events"] for day in days)
                    value = weighted / combined[scope]["events"]
                    check(math.isclose(value, combined[scope][metric][side], abs_tol=1e-12),
                          f"{role} {scope} {metric} {side}")
    for name, scope in (("macro", "all"), ("catalog_macro", "catalog")):
        for metric, vals in study[name].items():
            for side in ("pool", "task"):
                mean = fmean(study["combined"][role][scope][metric][side] for role in ("search", "rec"))
                check(math.isclose(vals[side], mean, abs_tol=1e-12), metric)
            check(math.isclose(vals["task"] - vals["pool"], vals["delta"], abs_tol=1e-12), metric)
    totals = Counter()
    for role in ("search", "rec"):
        counts = study["target_changes"][role]
        result = study["combined"][role]
        for key in ("hit_up", "hit_down", "ndcg_only"):
            check(type(counts[key]) is int and counts[key] >= 0, role + " target count")
        check(sum(counts[k] for k in ("hit_up", "hit_down", "ndcg_only")) ==
              result["changed"]["events"], role + " changed targets")
        for key, rows in (("credit_gained", "hit_up"), ("credit_lost", "hit_down")):
            check(0 <= counts[key] <= counts[rows] and
                  (counts[key] == 0) == (counts[rows] == 0), role + " hit credit")
        net = counts["credit_gained"] - counts["credit_lost"]
        for scope in ("all", "catalog", "changed"):
            value = result[scope]
            implied = value["hit"]["delta"] * value["events"] if value["events"] else 0
            check(math.isclose(net, implied, abs_tol=1e-9), role + " net hits")
        totals.update(counts)
    result = {k:study[k] for k in ("combined","macro","catalog_macro","target_changes")}
    result["total_changes"] = dict(totals)
    result["totals"] = dict(totals_by_scope)
    return result


def report():
    return dict(version=VERSION, catalog=catalog_checks(), ranking=rank_checks(), eligibility=eligibility(), days=daily(),
                grid=weighting(), gensar=forecasts())


def summary(result):
    """Print the paper comparisons with their denominators and units."""
    ranking = result["ranking"]
    totals = ranking["totals"]
    changes = ranking["total_changes"]
    lines = [
        f"SIDDuet {result['version']} | Checked published aggregates",
        "Raw logs and model inference are not required for this check.",
        "",
        "KuaiSAR click recovery (Table 4)",
        f"  {totals['all']:,} click rows, including {totals['catalog']:,} targets in the catalog.",
        f"  Of the catalog rows, {totals['beam']:,} had the target code among the top 50.",
        f"  On {totals['different_top10']:,} catalog rows the top ten changed (including order and ties).",
        f"  Hit@10 or NDCG@10 for the clicked item changed on {totals['changed']:,} rows:",
        f"    {changes['ndcg_only']:,} NDCG-only changes, {changes['hit_up']:,} hits gained, "
        f"{changes['hit_down']:,} lost.",
    ]
    for role, label in (("search", "Search"), ("rec", "Recommendation")):
        counts = ranking["target_changes"][role]
        lines.append(f"  {label}: {counts['hit_up']:,} gained, {counts['hit_down']:,} lost.")
    hit = ranking["macro"]["hit"]
    lines.append(f"  Equal-task Hit@10, all clicks: {hit['pool']:.4%} pooled, {hit['task']:.4%} task-specific.")
    lines.extend(["", "KuaiSAR exposure log loss (Section 4)"])
    for date, day in result["days"].items():
        lines.append(f"  {date}: {day['scored']:,} scored events, {day['reduction_percent']:.2f}% lower loss.")
    lines.extend(["", "Qilin GenSAR shared prefix (Table 3 and group selection)"])
    for key, label in (("first", "91 min"), ("additional", "4 h")):
        window = result["gensar"][key]
        gain = result["eligibility"][key]["gain"][0]["macro"]
        low, high = window["ci_millinat"]
        lines.extend([
            f"  {label}: {window['requests']:,} requests, pooled minus task loss {gain:.6f} nats.",
            f"    High-JSD reach {window['high']:,} vs. {window['random']:,.2f} expected at random.",
            f"    Gain over random {window['gain_millinat']:+.3f} [{low:.3f}, {high:.3f}] in 0.001 nats.",
        ])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true",
                        help="Print a short report with click counts and forecast gains instead of JSON.")
    args = parser.parse_args()
    result = report()
    print(summary(result) if args.summary else json.dumps(result, indent=2, allow_nan=False))
