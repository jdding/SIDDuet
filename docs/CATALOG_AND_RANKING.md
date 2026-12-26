# Compare exposure forecasts and click rankings

[Forecast exposures from timed requests](#table-3-with-your-own-data) or [rank clicked items on a fixed beam](#score-your-own-beams). If you have a SID map, counts and code probabilities, the [end-to-end example](../examples/end_to_end/README.md) builds member shares and scores the resulting beams in one command.

## Table 3 with your own data

Start in the checkout. Python 3.10+ and NumPy are enough. Choose new directories for the example and its outputs.

```sh
python -m pip install -e '.[calibration]'
SIDDUET_WORK=$(mktemp -d)
python analysis/comparisons/example_catalog.py "$SIDDUET_WORK/input"
sidduet compare-catalogs --input "$SIDDUET_WORK/input" --map "$SIDDUET_WORK/input/map.csv" --depth 1 --out "$SIDDUET_WORK/result"
```

The example has six invented items. Four have earlier exposure in both tasks. The first token groups them, while their complete IDs are unique. Replace the two input paths with your own data. Omit `--depth` for full codes. The program reads local files and writes aggregate `stages.csv` and `comparison.json` only.

- **Map**. UTF-8 `.csv` or `.csv.gz` with `item_id` and `sid` (a nonempty JSON token array). Use one catalog per file, one row per item. Multiple items can share a code. For example, pass one of the shipped [compressed maps](../data/adapted_maps/README.md) with matching item IDs. The reader keys on `item_id` alone, even if a `dataset` column is present. Declare the full comparison catalog with this file. Include all relevant items, including those with zero historical counts. Unmapped exposures are skipped and coverage is reported.
- **Exposures**. Supply `train.jsonl`, `validation.jsonl` and `audit.jsonl`, one JSON object per request. An example row follows. Use globally unique request hashes and stable pseudonymous user hashes, in string form. Use the file stem as split, search or rec as role, finite timestamps in consistent units and a list of exposed IDs. Training ends strictly before both later sets. Use disjoint validation and audit users. A user may have training history. Hashing alone does not anonymize a log.
- **Before interpreting**. Building the map or filtering items with future information makes the comparison retrospective. Freeze a map and specify which items were available at decision time for operational use.

```json
{"split":"train","request_hash":"evt-6","user_hash":"u9","role":"search","timestamp_start":1,"timestamp_end":1,"exposed_item_ids":["a","b"]}
```

| Step | Which requests? | What changes? |
| --- | --- | --- |
| A | Scorable on supplied map | Fit counts and select the two rules and strengths on validation users. |
| B | Only requests scorable on the restricted map | Reuse A's losses, including the original members and weights. |
| C | Same request IDs as B | Keep items seen in both training tasks. Rebuild shared codes, counts and request weights, retaining A's estimator types and strengths. |
| D | Same representation and requests as C | Select strengths on restricted validation data, holding estimator types fixed. |

Each request puts equal mass on its exposed shared codes and then equal mass on distinct exposed members of each. Pool and task are mean negative log probabilities in nats. Gain equals pool minus task. Gap equals search gain minus recommendation gain. Compare absolute losses on identical support, particularly C versus D. A change in support changes the prediction problem. If validation chooses fallback, the task distribution equals the pool by design. The CLI reports an error for missing task support, no shared codes or an unstable user bootstrap.

For the two Qilin windows, use the [same input directories](../analysis/cohort_sensitivity/README.md) as the fixed replay. Each must contain `train.jsonl`, `validation.jsonl` and `audit.jsonl`. Set `FIRST` to the [short window](../data/native_exports/README.md) and `ADDITIONAL` to the [four-hour window](../analysis/reuse_validation/SHARED_WINDOW_README.md). The public map has 20,540 items. The fixed replay verifies all six file hashes. The general command below also accepts your own data.

```sh
FIRST=/path/to/short-window/requests
ADDITIONAL=/path/to/four-hour-window/restricted/inputs
OUT=$(mktemp -d)
MAP=data/native_exports/native_maps/gensar_semantic.csv
sidduet compare-catalogs --input "$FIRST" --map "$MAP" --depth 2 --windows 2 --seed 12120 --out "$OUT/short"
sidduet compare-catalogs --input "$ADDITIONAL" --map "$MAP" --depth 2 --windows 2 --seed 12121 --out "$OUT/four_hour"
```

The [short](../reports/comparisons/catalog_short.json) and [four-hour](../reports/comparisons/catalog_four_hour.json) comparisons are follow-ups. Both use 10,000 draws with the same user multiplicities across roles and stages. Percentile limits condition on the selected estimates. D−A uses the original two-window family. C−A and D−C share a separate four-comparison Bonferroni family. One new window defaults to factors 1 and 2. This sequence of comparisons is path-dependent. It cannot identify causal shares of the change.

## Score your own beams

For each request, export the candidate semantic IDs once. Score every member twice using the **same** code log probability. Only its share within the code changes.

If you need to compute these shares from historical exposures, start with the [history-to-beam example](../examples/end_to_end/README.md). The catalog comparison above reports aggregate losses. This example computes the per-item probabilities needed here.

```sh
python3 -I -B analysis/comparisons/joint_scores.py analysis/comparisons/paired_beams.jsonl --k 1
# After an editable install
sidduet joint-scores analysis/comparisons/paired_beams.jsonl --k 1
```

The [two synthetic requests](../analysis/comparisons/paired_beams.jsonl) share a beam. Code X has probability 0.6 and contains items a and b. Code Y has probability 0.4 and contains c. Under pooling, c wins with 0.4 against 0.3 for each sibling. The search shares put a first with 0.45. The recommendation shares put b first with 0.45.

| Request | Clicked item | Pooled winner | Task winner | Change in Hit@1 |
| --- | --- | --- | --- | ---: |
| Search | a | c | a | +1 |
| Recommendation | c | c | b | −1 |

### JSON Lines input

Keep logs on your machine. Write one JSON object per clicked row. For a request with several clicks, repeat its beam with each clicked target. Keep out-of-catalog targets and empty beams in the input. The first row above looks like this when expanded for reading.

```json
{
  "task": "search",
  "target": "a",
  "codes": [
    {
      "id": "X",
      "logp": -0.5108256237659907,
      "members": [
        {
          "id": "a",
          "pool": 0.5,
          "task": 0.75
        },
        {
          "id": "b",
          "pool": 0.5,
          "task": 0.25
        }
      ]
    },
    {
      "id": "Y",
      "logp": -0.916290731874155,
      "members": [
        {
          "id": "c",
          "pool": 1,
          "task": 1
        }
      ]
    }
  ]
}
```

- `task` is `search` or `rec`. `target` is the clicked item. Use the same ID type throughout. Strings and integers are distinct.
- Each entry in `codes` has a unique `id`, a finite natural log probability `logp` and a nonempty `members` array. The beam can carry less than unit probability. An empty beam counts as a miss under both rules.
- Each member has an `id` and two positive probabilities. `pool` is its pooled share. `task` is its share for this request’s task. Each set sums to one per code within a tolerance of 1e−7. Supply every eligible member exactly once. Use earlier data to estimate the shares.

### Using a neural retriever

For a decoder, add the conditional token log probabilities along each complete code path under the model’s decoding convention. Export the unpenalized log probability before length normalization or other beam heuristics. If you have logits, apply log-softmax over the model’s token distribution at each step first. A rank, a length-penalized score or a score for one item cannot stand in for a code log probability.

Keep the beam exactly as retrieved, including misses. For each candidate item the scorer adds `logp` to the log of its share and ranks across all codes. The CLI reports results by task at the requested cutoff (default 10). It reads local predictions and runs no model inference.

Read `requests`, `empty_beams` and `target_in_beam` first. Each counts clicked rows, including repeated beams for multiple clicks. The last field counts rows where the clicked item is among the supplied members. Only those rows can gain or lose a hit. To distinguish a target outside the catalog from one whose code the retriever missed, check membership in the original catalog separately.

Compare `hit_up` and `hit_down` in `target_changes`. If scores tie at the cutoff, `credit_gained` and `credit_lost` can be fractional. The scorer averages over possible tie orders. Per-task Hit and NDCG are fractions. Multiply a Hit delta by 100 to compare it with percentage points in Table 4.

The [UniSAR example](../analysis/model_reuse/REPLAY.md) uses scores for 100 candidate items per request to study coverage. Table 4 uses code probabilities from historical click counts. The example above illustrates how to use a different scorer without claiming a neural retrieval result.

## Table 4 on KuaiSAR

From the checkout root, set `K` to the licensed KuaiSAR directory described in [the data protocol](PREPROCESSING_PROTOCOL.md). The script prints the aggregate JSON to standard output.

```sh
python -m pip install -e '.[provider]'
K=/path/to/KuaiSAR_final
python analysis/comparisons/rank_clicks.py "$K"
```

The [aggregate output](../reports/comparisons/rank_clicks.json) contains no per-user rows. This is a history-count retriever on a fixed behavior RQ map. It does not use a neural decoder.

1. Keep the 80,899 mapped items seen in both tasks before May 28, 2023 at 20:00 UTC+8. Include singleton codes. Reuse the earlier event experiment's tuning window and selected pooling and shrinkage strengths. Estimate member shares from exposure rows in shared codes, giving equal mass to the two tasks when pooling. Singletons receive unit mass.
2. At each midnight on May 29 and 30, use only earlier observations. Count clicked rows per code in the catalog for each search keyword or recommendation user. For a context with n prior clicks and n_g in code g, rank codes by (n_g + p_g)/(n+1). The task marginal p_g equals (global clicks in g + 1/G)/(total catalog clicks + 1) with G codes. For a new context the marginal alone ranks codes. Break code ties by canonical code order.
3. Hold the top 50 codes fixed. Multiply code probabilities by each member distribution and rank the resulting items. Average metric credit over uniform orderings of exact score ties. Score each positive row once (click_cnt > 0 or click > 0), including out-of-catalog misses. This is logged click recovery, not an estimate of online engagement. The algorithm prunes only members with at least ten strictly stronger siblings and checks against the [general scorer](../analysis/comparisons/joint_scores.py).
4. Combine both days within task and weight tasks equally. For each metric, center the per-row paired change at its task mean, sum by user across days and tasks with weights 1/(2 n_task), and sum squared user contributions times U/(U−1) to estimate variance. The normal intervals adjust for two metrics with Bonferroni. The in-catalog subset is a separate exploratory family. Both condition on the histories and fitted models.

Of 755,179 positive rows, 44,902 targets were eligible. Of those, 44,633 rows changed at least one candidate’s expected Hit@10 or NDCG@10 credit. Changes include reordering within the top ten and shifts in tie credit. They can occur even when the same items stay in the top ten. Of those 44,902 clicks, 28,974 had the target code among the 50 candidates. Only 371 rows changed the clicked item's own Hit@10 or NDCG@10 credit. A repeated list counts once for each positive row. No credit can change for an item outside the fixed candidates.

### Which targets change?

Run `sidduet verify-comparisons` and inspect `ranking.target_changes`. A row contributes to at most one count. If hit credit stays fixed and discounted gain changes, it contributes to `ndcg_only`. Otherwise a change in hit credit contributes to `hit_up` or `hit_down`. The [general scorer](../analysis/comparisons/joint_scores.py) returns the same fields for your own code scores at the chosen cutoff. Ties across the cutoff can give fractional credit, so compare `credit_gained` and `credit_lost` as well as counts.

| Task | Click rows | NDCG only | Hit up | Hit down | Net hit credit |
|---|---:|---:|---:|---:|---:|
| Search | 31,364 | 55 | 3 | 1 | +2 |
| Recommendation | 723,815 | 246 | 32 | 34 | −2 |

All 70 changes in hit credit were full hits in this replay. Their sum cancels. The change in task-averaged Hit@10 is (2/31,364 − 2/723,815)/2, or 0.00003050. The same calculation for the catalog panel uses 1,252 and 43,650 as the two denominators.

For May 29 and 30, `days` reports loss reductions of 2.92% and 2.67%. Each percentage divides the average of the two task gains by the average of their pooled losses. The forecast uses exposure rows within shared codes. The ranking evaluation includes every positive click row, even when its target falls outside the catalog.
