# Quickstart

Use Python 3.10 or later from the unpacked directory. For the CLI, install with `python3 -m pip install -e .`. Keep logs and predictions outside the checkout.

## Compare two rankings on the same codes

Start with the [two-request example](analysis/comparisons/paired_beams.jsonl).

```sh
python3 -I -B analysis/comparisons/joint_scores.py analysis/comparisons/paired_beams.jsonl --k 1
```

Search gains one hit and recommendation loses one. After installation, run `sidduet joint-scores your_beams.jsonl --k 10` for your own model. The [input guide](docs/CATALOG_AND_RANKING.md#score-your-own-beams) explains the fields, how to export decoder probabilities and how to count misses and ties.

For `sidduet calibrate`, use two CSVs joined on `dataset,item_id`. The [count table](samples/synthetic_role_label_counts.csv) has columns `dataset,item_id,role,label,count`. Use `search` or `rec` for the role and a nonnegative integer count. The calibration sums over labels. The [map](samples/synthetic_sid_map.csv) has columns `dataset,item_id,sid`. Each dataset and item pair has one code. Section 4 below runs both files.

## Check published results without provider logs

~~~sh
python3 -I -B analysis/comparisons/verify_results.py
# Equivalent command after editable installation
sidduet verify-comparisons
~~~

On KuaiSAR, daily exposure log loss fell by 2.92% and 2.67%. In the ranking replay, 301 clicks changed discounted gain alone. Another 35 gained a hit and 35 lost one. The output gives totals under `ranking.total_changes` and the breakdown under `ranking.target_changes`.

On Qilin, filtering the catalog changes which requests can be scored. Use the [six-item example](docs/CATALOG_AND_RANKING.md) to separate the effect of filtering from the effect of retuning. The [reproduction guide](analysis/comparisons/README.md) lists the licensed inputs for individual replays.

## 1. Verify Table 2 from the release

Use the archived draws to check the printed numbers. The provider replay uses a [separate deterministic random stream](docs/COUNT_REFERENCE_CALIBRATION.md) and estimates the same reference again. For example, the KuaiSAR GRID band-matched disjoint-leader rate is 63.08% in the article and 63.12% in the separate replay. To inspect weighted JSD, use the item_weighted_jsd and observation_weighted_jsd fields in [the archived metrics](reports/diagnostics_mc1999_20261020/MC1999_RESULTS.json).

Run the verifier from this directory.

```sh
python3 -I -B scripts/verify_table2.py
# or, after `pip install -e .`:
sidduet verify-table2
```

The command prints the six adapted Table 2 rows as CSV in ~0.04 s (<20 MiB RAM). It recomputes each reference mean and two-sided Monte Carlo p-value from the 1,999 saved draw means, then reapplies BH and BY across both six-comparison families. For KuaiSAR/GRID the printed row is `kuaisar,grid,3462,0.132,0.158,0.154,60.60%`. To independently rebuild all six adapted Table 2 rows (and the two zero-behavior content-only sensitivity rows) from provider files and the shipped `data/adapted_maps/` files, run:

```sh
sidduet replay-table2 --dataset qilin --provider-root /path/to/qilin/snapshot \
  --include-content-sensitivity --out-json /tmp/qilin_t2.json --out-csv /tmp/qilin_t2.csv
sidduet replay-table2 --dataset kuaisar --provider-root /path/to/KuaiSAR_final \
  --include-content-sensitivity --out-json /tmp/kuaisar_t2.json --out-csv /tmp/kuaisar_t2.csv
```

See [data/adapted_maps/README.md](data/adapted_maps/README.md) and [reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv](reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv) for the separate provider replay of the leader rates. Use the [archived weighting comparison](analysis/comparisons/README.md) for the exact figures in Section 3.1.

## 2. Replay Qilin GenSAR shared-prefix calibration from public inputs

Obtain the `notes` shards and search/recommendation train and test Parquet files from the [pinned Qilin provider snapshot](https://huggingface.co/datasets/THUIR/Qilin/tree/2d79000cef450b99f6423357ce86e5c132d32dd5) under provider terms. Keep the five subdirectories and original filenames; [data/native_exports/QILIN_CALIBRATION_INPUTS.json](data/native_exports/QILIN_CALIBRATION_INPUTS.json) lists the nine files and their SHA-256 hashes.

In an environment with NumPy and PyArrow (`pip install -e ".[provider]"`):

```sh
python3 -I -B scripts/replay_qilin_calibration.py \
  --provider-root /path/to/qilin/snapshot --out-json /tmp/qilin-calibration.json
# or:
sidduet replay-qilin --provider-root /path/to/qilin/snapshot --out-json /tmp/qilin-calibration.json
```

Expected: `PASS_QILIN_CALIBRATION_EXAMPLE`. The report joins 20,540 of 20,540 paired items (100.00%) across 4,021 collision groups, with observed equal-group allocation JSD `0.069` vs. band-matched `0.087` and exact-total `0.086` (1,999 draws each; `p = 0.001`) and disjoint-leader rate `30.74%`. This bridges the calibration workflow to the primary GenSAR prefix view evaluated in Table 3.

## 3. Validate the release and run the synthetic workflows

```sh
python3 -I -B scripts/validate_release.py
# or:
sidduet validate
```

Expected: `PASS_PUBLIC_RESOURCE_SMOKE` (~2.8 s, ~26 MiB RAM). This checks complete SHA-256 manifest integrity, protocol contracts, and the synthetic count, map-join, collision, and fixed-candidate interfaces.

## 4. Calibrate your own counts and SID maps

Install the calibration extra and run the shipped example. The output directory is fresh on each run.

```sh
python3 -m pip install -e ".[calibration]"
SIDDUET_OUT=$(mktemp -d)
sidduet calibrate \
  --role-counts samples/synthetic_role_label_counts.csv \
  --sid-map demo-view=samples/synthetic_sid_map.csv \
  --draws 199 --seed 20261104 \
  --out-json "$SIDDUET_OUT/result.json" --out-csv "$SIDDUET_OUT/result.csv"
```

On a single CPU, 1,999 draws across both count-matched references take ~9.1 s (58 MiB peak RSS) at Qilin scale (20,540 items, 4,021 collision groups) and ~61.2 s (113 MiB peak RSS) at KuaiSAR scale (97,729 items, 3,462 groups). See [docs/COUNT_REFERENCE_CALIBRATION.md](docs/COUNT_REFERENCE_CALIBRATION.md) and [docs/BRING_YOUR_OWN_DATA.md](docs/BRING_YOUR_OWN_DATA.md) for custom schemas.

With the same two tables, export groups for [upper-tail human inspection](docs/COUNT_REFERENCE_CALIBRATION.md#inspect-individual-groups). This sample covers 8/8 common items. Both groups are ranked against the full collision-group distribution.

```sh
sidduet inspect-groups \
  --role-counts samples/synthetic_role_label_counts.csv \
  --sid-map demo=samples/synthetic_sid_map.csv \
  --top-groups 2 --out-csv "$SIDDUET_OUT/groups.csv"
```

## 5. Run the local three-workflow web demo

```sh
sidduet demo --port 8765
# or:
python3 -I scripts/serve_demo.py --port 8765
```

Open <http://127.0.0.1:8765> and click **Run all three workflows**. In the live prediction audit, one of two requests per task has paired target observations. Both ranking summaries come from the same scores and candidates. The three smoothing rules use fixed strengths and share the same held-out counts.
