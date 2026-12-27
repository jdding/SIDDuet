# Analyze your own catalog

Choose the check that fits your inputs. Run each command from your checkout and keep logs and model outputs in a private directory.

| I have | Start here | Result |
| --- | --- | --- |
| A SID map and two exposure counts per item | [Calibrate and inspect groups](COUNT_REFERENCE_CALIBRATION.md) | Within-code divergence and the leading items by task |
| A map and timestamped exposure requests | [Compare catalogs](CATALOG_AND_RANKING.md#table-3-with-your-own-data) | Held-out losses with and without catalog restriction and retuning |
| A map, historical counts and a retriever’s code probabilities for later clicks | [Build shares and rank clicks](../examples/end_to_end/README.md) | Hits gained and lost with the same candidate codes |
| Code probabilities and both sets of member shares already computed | [Score your own beams](CATALOG_AND_RANKING.md#score-your-own-beams) | Hit and NDCG by task |
| Item scores for fixed candidates | [Check target coverage](#3-attach-predictions-or-test-pooling) | Metrics on all requests and on paired targets |

Try the complete count-to-ranking path with three invented items, two codes and two clicks. It uses Python 3.10+ and the standard library.

```sh
python3 -I -B examples/end_to_end/run.py
```

Search gains one hit and recommendation loses one. To replace the inputs, see the [three input files and smoothing rule](../examples/end_to_end/README.md#use-your-own-retriever).

For this ranking example, put `map.csv`, `counts.csv` and `clicks.jsonl` for one catalog in the same directory. You can use a two-column `item_id,sid` map when every count row has the same nonblank `dataset`. The scorer uses each code exactly as supplied. For prefix ranking, use that prefix in the map and supply its log probability in the beam. The calibration and admission commands below require the explicit `dataset` column in the map.

## Working with counts

If your table already has `dataset,item_id,role,label,count`, you can run [`sidduet inspect-groups`](COUNT_REFERENCE_CALIBRATION.md#inspect-individual-groups) directly with a SID map. It reports coverage and exports high-JSD groups with both leaders’ counts and shares.

With just two counts per item, use the same `label` value (such as `all`) on every row for calibration. The calibration sums over this field. Analyses of contextual label distributions require real labels. To import a different column layout or build those analyses, follow the steps below.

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

For coverage on fixed item candidates, export finite scores with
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

For later exposure prediction, [compare catalogs](CATALOG_AND_RANKING.md#table-3-with-your-own-data) using train, validation and audit requests with stable local user identifiers for clustered intervals.

## A real input-conversion check

`analysis/model_reuse/prepare_observations.py` reads the provider-processed UniSAR KuaiSAR files and produces a business-style CSV, a direct reference count table and an illustrative category-path map. The documented 1,024-user sample yields 320 common items; importing the business-style CSV reproduces the direct topology byte for byte and joins all 320 mapped items. It uses positive histories and truncated clicked-item sessions. It is a portability example on another view of KuaiSAR, not an additional independent dataset or evidence of outside adoption. See `analysis/model_reuse/README.md` for the reproducible commands and exact source requirements.
