# Analyze your own catalog

[Table 3 with your own map and Table 4 with KuaiSAR](CATALOG_AND_RANKING.md). Try the six-item example, inspect fixed and retuned losses and reproduce the click ranking comparison.

Run SIDDuet inside the environment that holds your data. The basic workflow needs a task-specific count table and, for code-group analysis, a mapping over the same item keys. It does not require uploading logs or retraining a recommender.

If your table already uses the canonical count schema, pass it and a SID map directly to [`sidduet inspect-groups`](COUNT_REFERENCE_CALIBRATION.md#inspect-individual-groups). It reports exact coverage and exports high-JSD groups, including each leader’s counts and shares in both tasks, for local human inspection.

## 1. Define the observation

Export four columns from your existing processing: item key, task, contextual label and positive integer count. Use the same label vocabulary across search and recommendation. State what a count means (for example, one exposure, one positive interaction or one retained transition), how labels were assigned and which time interval was included. SIDDuet does not infer these meanings or make differently constructed observations equivalent.

For a source CSV with `catalog_item,service,context_category,observations`, create a local JSON configuration:

```json
{
  "dataset": "my_catalog_v1",
  "fields": {"item_id": "catalog_item", "role": "service", "label": "context_category", "count": "observations"},
  "role_values": {"query": "search", "feed": "rec"}
}
```

Use a distinct dataset identity for a changed item namespace or preprocessing view. Missing item keys or labels, unknown task values and nonpositive or noninteger counts fail explicitly. Repeated item/task/label rows are summed.

```sh
python3 -I scripts/import_role_counts.py \
  --input /local/business_counts.csv --config /local/fields.json \
  --out-csv /local/new/counts.csv --out-json /local/new/import.json

python3 -I scripts/build_role_topology.py \
  --role-counts /local/new/counts.csv \
  --out-csv /local/new/topology.csv --out-json /local/new/topology.json
```

Keep real counts and item rows local. Only items with positive observations in both tasks enter this topology. Inspect the resulting item count, boundary ties and all four cells, including empty cells. A changed input view can produce different bins under the same numerical algorithm.

## 2. Supply a mapping

Export `dataset,item_id,sid` in CSV; `sid` is a nonempty JSON token list quoted as one CSV field. Tokens must be nonblank strings or integers; strings and integers remain distinct. JSON whitespace and Unicode escaping do not change code identity. Legacy nonblank opaque SIDs (as in the synthetic fixtures) remain supported and are preserved exactly. Empty/missing SIDs, invalid list tokens, incorrect CSV row widths, duplicate headers and duplicate dataset/item keys (even identical rows) are rejected before outputs are written. Dataset and item keys are exact identities and must match the count table. A privately remapped catalog needs its actual bridge; equal-looking integers are not a bridge. The Qilin-specific native converter is not needed for this generic path.

```sh
python3 -I scripts/admit_sid_family.py \
  --topology /local/new/topology.csv --sid-map /local/map.csv \
  --family my_supplied_map \
  --out-csv /local/new/admission.csv --out-json /local/new/admission.json
```

The report gives map coverage, collisions and group composition. A category-path map can exercise the interface; label it as a catalog grouping rather than a learned tokenizer.

To calibrate task allocation, run the [general count-reference command](COUNT_REFERENCE_CALIBRATION.md)
on the same count table and one or more named maps:

```sh
python3 -I scripts/calibrate_task_allocation.py \
  --role-counts /local/new/counts.csv --sid-map my_map=/local/map.csv \
  --draws 1999 --seed 20261104 \
  --out-json /local/new/calibration.json --out-csv /local/new/calibration.csv
```

This compares within-code allocation JSD with paired band-matched and exact-total
regroupings. Dataset names and common-item counts come from your inputs. NumPy is
required for this analysis; no provider file, quantizer fitting or model is needed.

## 3. Attach predictions or test pooling

For model inspection, export finite scores with
`dataset,unit_id,role,candidate_id,is_target,score`. Each request needs one target and distinct candidates. Use the paired topology built from the count table. Check that it uses the same dataset and item keys as the scores.

```sh
python3 -I -B scripts/adapt_method_scores.py \
  --scores /local/scores.csv --topology /local/new/topology.csv \
  --method-id my_model --method-paradigm discriminative --score-direction higher_is_better \
  --allow-unpaired-targets --out-csv /local/new/adapted.csv
python3 -I -B scripts/evaluate_fixed_candidates.py \
  --candidates /local/new/adapted.csv --paired-target-slices \
  --out-csv /local/new/metrics.csv --out-json /local/new/metrics.json
```

For each dataset and task, divide the `paired_target=covered` request count by
the `all` count. Read NDCG@10 from the same rows. An absent covered row means
zero paired requests and no covered score. The adapter keeps every candidate
in the audit. It still requires all targets to match when the flag is omitted.
The evaluator averages gain over exact-score ties.

For a later exposure-allocation comparison, use the separate request and map interfaces in `analysis/reuse_validation/README.md`. That workflow needs declared temporal splits and stable local user identifiers for clustered intervals. It has additional input requirements beyond the count table.

## A real input-conversion check

`analysis/model_reuse/prepare_observations.py` reads the provider-processed UniSAR KuaiSAR files and produces a business-style CSV, a direct reference count table and an illustrative category-path map. The documented 1,024-user sample yields 320 common items; importing the business-style CSV reproduces the direct topology byte for byte and joins all 320 mapped items. It uses positive histories and truncated clicked-item sessions. It is a portability example on another view of KuaiSAR, not an additional independent dataset or evidence of outside adoption. See `analysis/model_reuse/README.md` for the reproducible commands and exact source requirements.
