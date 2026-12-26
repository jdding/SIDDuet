# Reconstruction Protocol

Run steps 1–5 in order from the checkout root in the same shell. The examples
use Python 3.10+ and the standard library. Step 1 creates a fresh directory
so you can follow this guide after running `sidduet validate`. Start at step 1
again for a new run. To see where the files went, run `echo "$REBUILD"`.

The active profile is `sr_sid_rolemap.topology.value_median.v2`. Its
[numeric and tie rules](TOPOLOGY_PROFILE_V2.md) apply to every step.
Keep any private counts, maps and joins local.

## 1. Materialize role-label counts

```bash
REBUILD=$(mktemp -d)
python3 -I -B scripts/materialize_role_label_counts.py \
  --events samples/synthetic_role_events.csv \
  --out-csv "$REBUILD/synthetic_materialized_role_label_counts.csv" \
  --out-json "$REBUILD/synthetic_role_label_materialization.json"
```

Normalized events use
`dataset,role,event_id,item_id,item_label,engaged,weight`. The materializer chooses
the dominant engaged label, falls back to exposures, and emits
`dataset,item_id,role,label,count`. Provider rules and direct KuaiSAR/Qilin
commands are in `PREPROCESSING_PROTOCOL.md`.

## 2. Build the topology

```bash
python3 -I -B scripts/build_role_topology.py \
  --role-counts "$REBUILD/synthetic_materialized_role_label_counts.csv" \
  --out-csv "$REBUILD/synthetic_role_topology.csv" \
  --out-json "$REBUILD/synthetic_role_topology.json"
```

The builder retains items with positive support in both roles. It uses sorted
stable summation, Q12 component equivalence, average component ranks, exact
RRF fractions with `k=60`, and value medians. H is strictly above the median;
L includes it. IDs order output rows but never split tied values. Empty high
bins and zero-count cells are valid output, not reconstruction failures.

The summary binds the input, builder, contract, output CSV, and semantic
key/rank/partition hashes. Reference results use CPython 3.12.14 on macOS arm64;
other runtimes must check the decision-key hashes before calling a build
compatible.

## 3. Admit a SID family

```bash
python3 -I -B scripts/admit_sid_family.py \
  --topology "$REBUILD/synthetic_role_topology.csv" \
  --sid-map samples/synthetic_sid_map.csv \
  --family synthetic_demo \
  --out-csv "$REBUILD/synthetic_admission_cells.csv" \
  --out-json "$REBUILD/synthetic_admission.json"
```

A SID map uses `dataset,item_id,sid`. Admission reports coverage and collision
structure. Outputs retain `topology_profile_id` and the exact topology-file
`topology_sha256`; item-level joins are not emitted.

## 4. Inspect within-code support

```bash
python3 -I -B scripts/evaluate_collision_diagnostic.py \
  --topology "$REBUILD/synthetic_role_topology.csv" \
  --sid-map samples/synthetic_sid_map.csv \
  --out-csv "$REBUILD/synthetic_collision_metrics.csv" \
  --out-json "$REBUILD/synthetic_collision_metrics.json"
```

The command ranks items by each role's support within an exact SID group and
emits aggregate NDCG@10. This is a support diagnostic, not model ranking or an
independent semantic-harm test. Its outputs carry the same topology identity.
Collision diagnostic v2 averages rank discounts within exact-support ties;
renaming item keys cannot change a slice. Archived v1 diagnostics keep their
original identity and values.

## 5. Attach existing scores

```bash
python3 -I -B scripts/adapt_method_scores.py \
  --scores samples/synthetic_method_scores.csv \
  --topology "$REBUILD/synthetic_role_topology.csv" \
  --method-id synthetic_discriminative_ranker \
  --method-paradigm discriminative \
  --score-direction higher_is_better \
  --out-csv "$REBUILD/synthetic_adapted_candidates.csv"

python3 -I -B scripts/evaluate_fixed_candidates.py \
  --candidates "$REBUILD/synthetic_adapted_candidates.csv" \
  --out-csv "$REBUILD/synthetic_fixed_candidate_metrics.csv" \
  --out-json "$REBUILD/synthetic_fixed_candidate_metrics.json"
```

Check the JSON summaries in `$REBUILD`. The example joins all eight items,
with 16 within-code evaluation units and eight fixed-candidate units.

Score inputs use `dataset,unit_id,role,candidate_id,is_target,score`. The adapter
requires one target per unit and distinct finite-scored candidates, preserves
the candidate domain, and attaches the target's topology to every candidate.
Its output adds `method_id`, `method_paradigm`, `score_direction`,
`topology_cell`, `rsd_bucket`, `rsi_mag_bucket`, `topology_profile_id` and
`topology_sha256`. Paradigms are `generative`, `discriminative` or `hybrid`;
score direction is `higher_is_better` or `lower_is_better`.

All topology consumers reject missing, old or mixed profile IDs and duplicate
item keys. The fixed evaluator requires one v2 profile and one topology SHA256
across its input, groups by method, and retains that identity in its outputs.
The historical fixed-candidate fixture is not a current
adapter export.

The evaluator reads supplied predictions; it does not train or reproduce the
supplying model. Old model observations remain tied to their original samples
and protocols. Do not relabel historical cell-balanced ranking or bootstrap
intervals as v2 results.

Record and registry validation are included in `scripts/validate_release.py`.
See `ROLEMAP_RECORD_PROTOCOL.md`, `METHOD_ADMISSION_PROTOCOL.md` and
`reports/PROFILE_EVIDENCE_INDEX.json` for their scope and evidence versions.

## Optional calibration with NumPy

With NumPy installed, reuse the counts from step 1 to compare the observed
allocation with two references that shuffle paired counts. This command uses
1,999 draws for each reference.

```sh
python3 -I -B scripts/calibrate_task_allocation.py \
  --role-counts "$REBUILD/synthetic_materialized_role_label_counts.csv" \
  --sid-map supplied=samples/synthetic_sid_map.csv \
  --draws 1999 --seed 20261104 \
  --out-json "$REBUILD/calibration.json" --out-csv "$REBUILD/calibration.csv"
```

For your own data, see the [input format and installation steps](COUNT_REFERENCE_CALIBRATION.md).
The [historical diagnostics](../analysis/diagnostic_extension_20261019/README.md)
use the original study inputs and protocols.
