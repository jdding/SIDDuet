# SIDDuet

[Download v0.6.2](https://codeload.github.com/jdding/SIDDuet/zip/refs/tags/v0.6.2) · [Quickstart](ARTIFACT_QUICKSTART.md) · [Map guide](docs/REPRESENTATION_PROTOCOL.md) · [License terms](docs/ETHICS_AND_LICENSE.md)

Several items share a semantic ID. Search favors one of them and recommendation favors another. If you keep the retriever’s code scores fixed, how often does using separate popularity estimates bring the clicked item back into the top ten?

On KuaiSAR, the top ten changed for 44,633 of the 44,902 clicks on items in the evaluation catalog. The clicked item entered 35 times and dropped out 35 times. [Check the counts](docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar) or [run the browser demo](https://jdding.github.io/SIDDuet/).

## Try the ranking comparison

Run these commands from the unpacked directory with Python 3.10 or later. They use the standard library and the files in this repository.

```sh
python3 -I -B analysis/comparisons/joint_scores.py analysis/comparisons/paired_beams.jsonl --k 1
python3 -I -B analysis/comparisons/verify_results.py
```

The first command scores two synthetic requests. Search gains one hit and recommendation loses one. The second checks the paper’s findings from published summaries. To repeat the first comparison with your retriever, [export one JSON object per request](docs/CATALOG_AND_RANKING.md#score-your-own-beams).

## Start with the inputs you have

| Inputs | What you can check | Guide |
| --- | --- | --- |
| ID map and exposure counts by task | Find codes where the two tasks favor different items. Check how unusual that split is at similar exposure volumes. | [Calibrate counts and inspect groups](docs/COUNT_REFERENCE_CALIBRATION.md) |
| ID map and timestamped exposures | Compare pooled and task-specific forecasts on later requests. Check how the catalog and smoothing affect the result. | [Compare catalogs](docs/CATALOG_AND_RANKING.md) |
| A retriever’s code probabilities, clicked targets and two sets of member shares | Count gains and losses on the same candidate codes, separately for each task. | [Score your own beams](docs/CATALOG_AND_RANKING.md#score-your-own-beams) |
| Item scores on fixed candidate sets | Measure how often the target has a history in both tasks. | [UniSAR coverage example](analysis/model_reuse/REPLAY.md) |

The [browser demo](https://jdding.github.io/SIDDuet/) runs Python in your browser. Select a code to compare its members’ shares, inspect target coverage or compare forecasts. The KuaiSAR and Qilin tables use published aggregates. To run the [local demo](docs/LOCAL_DEMO.md), use `python3 -I -B scripts/serve_demo.py --port 8765` and open [localhost](http://127.0.0.1:8765/).

## Install and Quickstart

Use Python 3.10+ from a SIDDuet checkout. The standard library covers verification and the synthetic workflows. The CLI uses an editable install so it can find scripts and artifacts in the checkout. Add NumPy with `.[calibration]` or NumPy and PyArrow with `.[provider]` for Qilin Parquet replay.

From the root of your SIDDuet checkout or unpacked source archive:

```sh
# Install the sidduet CLI from this checkout
python3 -m pip install -e .

# 1. Verify the six adapted Table 2 rows from saved draws
sidduet verify-table2          # or: python3 -I -B scripts/verify_table2.py

# 2. Check SHA-256 manifest integrity and run the standard-library smoke suite
sidduet validate               # or: python3 -I -B scripts/validate_release.py

# 3. Launch the local browser interface
sidduet demo --port 8765       # or: python3 -I scripts/serve_demo.py --port 8765
```

For your own counts and item-to-code maps, map local CSV columns with `sidduet import-counts` ([Bring your own data](docs/BRING_YOUR_OWN_DATA.md)) and run `sidduet calibrate` ([Count-reference calibration](docs/COUNT_REFERENCE_CALIBRATION.md)):

```sh
python3 -m pip install -e ".[calibration]"
sidduet calibrate \
  --role-counts /path/to/counts.csv \
  --sid-map baseline=/path/to/baseline.csv \
  --sid-map candidate=/path/to/candidate.csv \
  --draws 1999 --seed 20261104 \
  --out-json /tmp/calibration.json --out-csv /tmp/calibration.csv
```

See [ARTIFACT_QUICKSTART.md](ARTIFACT_QUICKSTART.md) for the Qilin provider-file replay (`sidduet replay-qilin`) and complete command reference.

## Measured CPU Runtime and Memory

Single-machine CPU benchmarks (Python 3 + NumPy, no GPU required):

| Workload | Scale | Wall time | Peak RSS |
| --- | --- | ---: | ---: |
| `sidduet verify-table2` | 6 rows × 2 references × 1,999 saved draws | 0.04 s | 19 MiB |
| `sidduet validate` | Full SHA-256 manifest + smoke suite | 2.8 s | 26 MiB |
| `sidduet calibrate` (Qilin scale) | 20,540 items, 4,021 groups, 1,999 draws × 2 refs | 9.1 s | 58 MiB |
| `sidduet calibrate` (KuaiSAR scale) | 97,729 items, 3,462 groups, 1,999 draws × 2 refs | 61.2 s | 113 MiB |
| Table 4, from licensed logs | 755,179 click rows, fixed top 50 codes | 8.6 s | 1,292 MiB |
| Two-window pooling bootstrap | 40,000 paired user-cluster draws, 10 endpoints | 6.9 s | — |

The Table 4 measurement is one local run of `python -B analysis/comparisons/rank_clicks.py "$K"` on an Apple M4 CPU with Python 3.12, NumPy 2.3.5 and PyArrow 21.0.0. Wall time and peak resident memory come from `/usr/bin/time -l`. The run includes reading the two KuaiSAR logs. It excludes installation and downloads.

## Relationship to SIDInspector

[SIDInspector](docs/RELATION_TO_SIDINSPECTOR.md) checks the exported mapping, including utilization, aliasing and behavioral alignment. SIDDuet joins two counts per item to a fixed map. It asks which members draw traffic in each task, which requests qualify for analysis, and whether separate counts improve forecasts on later requests.

## Data and Method Coverage

| Evidence | Verified scope |
| --- | --- |
| Paired task observations | KuaiSAR: 97,729 common items; Qilin: 20,540 common items |
| Native semantic-ID components | GenSAR quantizer and ReSID GAOQ; six declared Qilin code views |
| Real joint-model predictions | UniSAR: 166,981 original 100-candidate test requests (2.93%–3.18% paired target coverage) |
| Historical study preservation | Original `v0.2.8` study reports and `v0.2.4` checkpoint assets preserved unchanged |

See [docs/METHOD_COVERAGE.md](docs/METHOD_COVERAGE.md) and [reports/README.md](reports/README.md) for full provenance and boundaries.

## Reproduce the Real Examples

- **All nine Table 2 rows** ([guide](data/adapted_maps/README.md)): uses the six minimal gzipped adapted maps and two zero-behavior content-only maps in `data/adapted_maps/` (`sidduet replay-table2`), plus `data/native_exports/` for the GenSAR prefix row (`sidduet replay-qilin`).
- **Qilin exposure-allocation forecasts** ([guide](analysis/reuse_validation/README.md)): uses the three shipped 20,540-item native maps and cohort under `data/native_exports/`. Obtain request Parquet files from the Qilin provider; no quantizer retraining is needed.
- **Complete UniSAR replay** ([guide](analysis/model_reuse/REPLAY.md)): download the separately licensed checkpoint parts from [v0.2.4](https://github.com/jdding/SIDDuet/releases/tag/v0.2.4) and obtain the pinned upstream source and processed KuaiSAR files.
- **Provider reconstruction** ([guide](docs/PREPROCESSING_PROTOCOL.md)): rebuild paired observations and contextual-label summaries locally from licensed KuaiSAR/Qilin files.

## License, Privacy, and Compatibility

- **Licenses (per file):** Code in `sidduet/`, `scripts/`, and `analysis/` is MIT; documentation and aggregate summaries are CC BY 4.0; derived Qilin catalog maps under `data/native_exports/` and `data/adapted_maps/qilin_*.csv.gz` are Apache-2.0; derived KuaiSAR catalog maps under `data/adapted_maps/kuaisar_*.csv.gz` and optional UniSAR checkpoint parts under `weights/unisar_kuaisar_v1/` are CC BY-NC-SA 4.0. See [LICENSE](LICENSE) and [docs/ETHICS_AND_LICENSE.md](docs/ETHICS_AND_LICENSE.md).
- **Privacy boundary:** Raw logs, user identifiers, query text, trajectories, and item-level paired label distributions are excluded from the release.
- **Naming compatibility:** SIDDuet was previously named RoleMap; legacy script paths, JSON schemas, and protocol identifiers (`sr_sid_rolemap.topology.value_median.v2`) remain supported unchanged for backward compatibility.
