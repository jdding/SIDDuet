# Quickstart

Use [SIDDuet v0.6.2](https://github.com/jdding/SIDDuet/tree/v0.6.2) for the paper. Choose the example that matches your question.

- **Forecast exposures.** The [six-item example](docs/CATALOG_AND_RANKING.md#table-3-with-your-own-data) compares the same forecast before and after a catalog restriction. It needs NumPy.
- **Recover a click.** The [two-click example](examples/end_to_end/README.md) splits two code scores among three items. It needs only the Python standard library.

Run commands from the unpacked directory with Python 3.10 or later. Keep provider files and predictions in a separate private directory. [Expected output](EXPECTED_OUTPUTS.md) lists the numbers to check.

## Try the example and check the paper totals

```sh
python3 -I -B examples/end_to_end/run.py
python3 -I -B analysis/comparisons/verify_results.py --summary
```

These commands need only the standard library. The [two clicks](examples/end_to_end/README.md) produce one hit gained in search and one lost in recommendation. To score your own clicks, [replace the three files](examples/end_to_end/README.md#use-your-own-retriever). If you already computed item shares, pass [joined rows](analysis/comparisons/paired_beams.jsonl) to [the scorer](docs/CATALOG_AND_RANKING.md#score-your-own-beams).

The second command reads published aggregates. KuaiSAR daily exposure log loss fell by 2.92% and 2.67%. Of 44,902 clicks on catalog items, 44,633 saw a change somewhere in the top ten and 28,974 had the clicked item’s code among the candidates. These counts overlap. The clicked item changed discounted gain alone 301 times, gained a hit 35 times and lost one 35 times. Omit `--summary` for JSON with `ranking.totals`, `ranking.total_changes` and `ranking.target_changes`.

To examine Qilin catalog filtering and retuning separately, try the [six-item forecast comparison](docs/CATALOG_AND_RANKING.md). The [result guide](analysis/comparisons/README.md) lists inputs for each paper result.

## Choose an installation

For an exact inventory check, run `python3 -I -B scripts/validate_release.py --strict` **before** installing in a fresh download. See [validation](#3-validate-the-release-and-run-the-synthetic-workflows) for the difference between strict and everyday checks.

The CLI reads scripts and data from this directory. Keep the checkout in place. On macOS or Linux, create an environment outside it and choose one install command from the table.

```sh
python3 -m venv ../sidduet-env
. ../sidduet-env/bin/activate
```

| Goal | Install from the repository root |
| --- | --- |
| CLI, saved results, ranking, offline demo | `python3 -m pip install -e .` |
| Also calibrate counts or compare catalogs with NumPy | `python3 -m pip install -e '.[calibration]'` |
| Also replay licensed provider data with NumPy, PyArrow and pandas | `python3 -m pip install -e '.[provider]'` |

For the pinned provider environment, use Python 3.12 and `python3 -m pip install -r requirements-provider.txt -e '.[provider]'`. The [historical forecast](analysis/reuse_validation/README.md) and [UniSAR](analysis/model_reuse/REPLAY.md) replays have separate environments.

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
python3 -m pip install -e '.[provider]'
SIDDUET_OUT=$(mktemp -d)
sidduet replay-table2 --dataset qilin --provider-root /path/to/qilin/snapshot \
  --include-content-sensitivity --out-json "$SIDDUET_OUT/qilin_t2.json" --out-csv "$SIDDUET_OUT/qilin_t2.csv"
sidduet replay-table2 --dataset kuaisar --provider-root /path/to/KuaiSAR_final \
  --include-content-sensitivity --out-json "$SIDDUET_OUT/kuaisar_t2.json" --out-csv "$SIDDUET_OUT/kuaisar_t2.csv"
```

See [data/adapted_maps/README.md](data/adapted_maps/README.md) and [reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv](reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv) for the separate provider replay of the leader rates. Use the [archived weighting comparison](analysis/comparisons/README.md) for the exact figures in Section 3.1.

## 2. Replay Qilin GenSAR shared-prefix calibration from public inputs

Obtain the `notes` shards and search/recommendation train and test Parquet files from the [pinned Qilin provider snapshot](https://huggingface.co/datasets/THUIR/Qilin/tree/2d79000cef450b99f6423357ce86e5c132d32dd5) under provider terms. Keep the five subdirectories and original filenames; [data/native_exports/QILIN_CALIBRATION_INPUTS.json](data/native_exports/QILIN_CALIBRATION_INPUTS.json) lists the nine files and their SHA-256 hashes.

Use the provider environment from the installation table. Choose one of the following commands.

```sh
SIDDUET_OUT=$(mktemp -d)
python3 -I -B scripts/replay_qilin_calibration.py \
  --provider-root /path/to/qilin/snapshot --out-json "$SIDDUET_OUT/qilin-calibration.json"
# or:
sidduet replay-qilin --provider-root /path/to/qilin/snapshot --out-json "$SIDDUET_OUT/qilin-calibration.json"
```

Look for `PASS_QILIN_CALIBRATION_EXAMPLE`. The report joins 20,540 of 20,540 paired items (100.00%) across 4,021 collision groups, with observed equal-group allocation JSD `0.069` vs. band-matched `0.087` and exact-total `0.086` (1,999 draws each; `p = 0.001`) and disjoint-leader rate `30.74%`. This bridges the calibration workflow to the primary GenSAR prefix view evaluated in Table 3.

## 3. Validate the release and run the synthetic workflows

```sh
python3 -I -B scripts/validate_release.py
# or:
sidduet validate
```

Look for `PASS_PUBLIC_RESOURCE_SMOKE` and the reports under `outputs/`. This checks complete SHA-256 manifest integrity, protocol contracts, and the synthetic count, map-join, collision, and fixed-candidate interfaces.

The default check warns about extra paths such as `.venv/` or `.DS_Store`. Add `--strict` to reject them. Both modes fail on a missing or changed release file and skip Git metadata and generated `outputs/`. The [expected output](EXPECTED_OUTPUTS.md) describes the generated reports.

## 4. Calibrate your own counts and SID maps

The [counts](samples/synthetic_role_label_counts.csv) use `dataset,item_id,role,label,count` with `role` set to `search` or `rec`. The [map](samples/synthetic_sid_map.csv) has one `sid` per `dataset,item_id`. Calibration sums counts across labels. Install the calibration extra and run the shipped example. The output directory is fresh on each run.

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

## 5. Run the local demo

```sh
python3 -I -B scripts/serve_demo.py --port 8765
# or after installation
sidduet demo --port 8765
```

Open <http://127.0.0.1:8765/>. Try the task and cutoff controls, then choose **Verify results** and **Run Python checks**. See [the demo guide](docs/LOCAL_DEMO.md) for online and offline execution.

## Measured CPU runtime and memory

These earlier single-machine CPU measurements indicate scale. The smoke suite and examples have grown since those measurements.

| Workload | Scale | Wall time | Peak RSS |
| --- | --- | ---: | ---: |
| `sidduet verify-table2` | 6 rows × 2 references × 1,999 saved draws | 0.04 s | 19 MiB |
| `sidduet validate` | Full SHA-256 manifest + smoke suite | 2.8 s | 26 MiB |
| `sidduet calibrate` (Qilin scale) | 20,540 items, 4,021 groups, 1,999 draws × 2 refs | 9.1 s | 58 MiB |
| `sidduet calibrate` (KuaiSAR scale) | 97,729 items, 3,462 groups, 1,999 draws × 2 refs | 61.2 s | 113 MiB |
| Table 4, from licensed logs | 755,179 click rows, fixed top 50 codes | 8.6 s | 1,292 MiB |
| Two-window pooling bootstrap | 40,000 paired user-cluster draws, 10 endpoints | 6.9 s | — |

The Table 4 measurement is one local run of `python -B analysis/comparisons/rank_clicks.py "$K"` on an Apple M4 CPU with Python 3.12, NumPy 2.3.5 and PyArrow 21.0.0. Wall time and peak resident memory come from `/usr/bin/time -l`. The run includes reading the two KuaiSAR logs. It excludes installation and downloads.
