# Can a different split of the same code scores recover a click?

From the unpacked repository, run this example with Python 3.10+ and the standard library.

```sh
python3 -I -B examples/end_to_end/run.py
```

The script reads three small files next to it and prints results without writing any files. Each click uses the same candidate codes and scores under both ranking rules.

| Task | Clicked item | Pooled winner | Task-specific winner | Change in Hit@1 |
| --- | --- | --- | --- | ---: |
| Search | a | c | a | +1 |
| Recommendation | c | c | b | −1 |

Try `--k 10`. All three items fit in the list, so both clicks stay hits. NDCG still changes because their ranks change.

## Follow one score

In [the map](map.csv), items a and b share code X. Item c has code Y to itself. The [retriever](clicks.jsonl) gives X probability 0.6 and Y probability 0.4.

- The [historical exposures](counts.csv) for a and b are 4 and 1 in search, 1 and 4 in recommendation. Pooling gives each item half of X. Their scores are both 0.3, so c wins at 0.4.
- For search, a gets a smoothed share of `(4 + 0.5) / (5 + 1) = 0.75`. Its score is `0.6 × 0.75 = 0.45`, ahead of c. In recommendation, b wins by the same calculation.

For a code with `m` members, add one uniform pseudo-observation to the combined counts, then add one pseudo-observation distributed according to that pool to each task. Here `S` and `R` are search and recommendation exposures, `T` is the chosen task and sums run over members of the code.

```text
pool[i] = (S[i] + R[i] + 1/m) / (sum(S) + sum(R) + 1)
task[i] = (T[i] + pool[i]) / (sum(T) + 1)
```

This teaching example fixes both smoothing strengths at one and pools raw counts. The [KuaiSAR replay](../../docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar) uses the validation-selected equal-task pool and shrinkage strengths, with counts refreshed each midnight. Both paths use [the same item scoring rule](../../analysis/comparisons/joint_scores.py).

## Use your own retriever

Place the following UTF-8 files in one private directory. Use one catalog and one history cutoff per run. Freeze the map and compute counts before the clicks you evaluate.

| File | Fields | Meaning |
| --- | --- | --- |
| [map.csv](map.csv) | `dataset,item_id,sid` or `item_id,sid` | Include every eligible item once, including unseen members. A SID may be a string such as `X` or a JSON token list. |
| [counts.csv](counts.csv) | `dataset,item_id,role,count` | Supply nonnegative integer exposure counts for `search` and `rec`. An optional `label` column is allowed. Repeated counts add up and missing counts are zero. |
| [clicks.jsonl](clicks.jsonl) | `task,target,codes` | One JSON object per clicked row. Each candidate code contains its `id` and finite natural log probability `logp`. |

Use a single nonblank `dataset` value throughout `counts.csv`. If the map includes `dataset`, it must match. For a two-column map, the script takes the dataset name from the counts. Check that both files use the same item namespace. Keep separate catalogs in separate directories.

The scorer matches the entire `sid` field. For example, the [six-item map](../../analysis/comparisons/example_catalog.py) assigns `[0,0]` and `[0,1]` to different items. Those codes remain distinct here. To score their shared prefix, put `[0]` in both map rows and supply the retriever’s log probability for `[0]` once in the beam. Apply the same depth to all codes, including when using a [native Qilin map](../../data/native_exports/README.md).

Use strings for item IDs and clicked targets, preserving leading zeros. For token-list SIDs, pass a JSON array as the candidate code ID. Keep the original unpenalized log probabilities and every candidate. See [exporting neural beams](../../docs/CATALOG_AND_RANKING.md#using-a-neural-retriever).

For a request with several clicked items, repeat the same beam once per clicked row and change only `target`. Keep empty beams (`"codes":[]`) and targets missing from the catalog or beam. They count as misses for both rules. An unknown candidate code stops the run because the scorer needs its full membership.

```sh
python3 -I -B examples/end_to_end/run.py --input /path/to/private-data --k 10
```

Read the number of targets in the beam before interpreting gains. Hit up and down count rows with higher and lower hit credit. A tie at the cutoff can change credit by less than one. Both metrics are fractions.

## Inspect or reuse the joined rows

Use a fresh output path. The exported file contains local IDs, targets, candidate probabilities and both sets of member shares. Keep it private.

```sh
SIDDUET_RESULTS=$(mktemp -d)
python3 -I -B examples/end_to_end/run.py --export "$SIDDUET_RESULTS/joined.jsonl"
python3 -I -B analysis/comparisons/joint_scores.py "$SIDDUET_RESULTS/joined.jsonl" --k 1
```

The shipped example recreates [paired_beams.jsonl](../../analysis/comparisons/paired_beams.jsonl). The second command prints detailed JSON, including fractional credit gained and lost. Add `--input /path/to/private-data` to the first Python command to export your own beams. Use the same cutoff in both commands.
