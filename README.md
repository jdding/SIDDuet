# SIDDuet

**When several items share a semantic ID, should search and recommendation split its score differently?**

[Download v0.6.2](https://codeload.github.com/jdding/SIDDuet/zip/refs/tags/v0.6.2) · [Quickstart](ARTIFACT_QUICKSTART.md) · [Try the demo](https://jdding.github.io/SIDDuet/) · [Use your data](docs/BRING_YOUR_OWN_DATA.md) · [Reproduce the paper](#reproduce-the-paper)

SIDDuet takes an item-to-code map and observations from both tasks. You can see [which items lead each code](https://jdding.github.io/SIDDuet/#codes), [test forecasts on later exposures](https://jdding.github.io/SIDDuet/#forecasts) and [replay clicks with the same candidate codes](https://jdding.github.io/SIDDuet/#rankings). Each comparison keeps the map fixed.

The paper’s [six-item example](docs/CATALOG_AND_RANKING.md#table-3-with-your-own-data) shows how filtering the catalog changes an exposure forecast. To see how a different split can recover a click, try the ranking example below.

## Try two clicks

From the unpacked directory, run the following with Python 3.10+. Both commands use the standard library. You need no installation, GPU or provider logs.

```sh
python3 -I -B examples/end_to_end/run.py
python3 -I -B analysis/comparisons/verify_results.py --summary
```

The first command reads three small files for two synthetic clicks on three items. Two items share 60% of the retriever’s probability. Pooling their histories gives each 30%, so a third item wins with 40%. Using search history raises the clicked item’s score to 45%.

| Synthetic click | Winner with pooled counts | Winner with task counts | Change in Hit@1 |
| --- | --- | --- | ---: |
| Search · a | c | a | +1 |
| Recommendation · c | c | b | −1 |

Try `--k 2` on the first command to see how ties split credit. At `--k 10` both clicks remain hits, but their ranks change. [Follow the arithmetic](examples/end_to_end/README.md#follow-one-score) or [run the demo offline](docs/LOCAL_DEMO.md).

## What changed on KuaiSAR?

The second command checks the released aggregates. In the [Table 4 replay](docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar), a count-based retriever supplied the same top 50 codes to both ranking rules.

| Question | Click rows |
| --- | ---: |
| How many clicks had a target in the evaluation catalog? | 44,902 of 755,179 |
| How often did any item’s top-ten Hit or NDCG credit change? | 44,633 of 44,902 |
| How often did the retrieved codes contain the clicked item? | 28,974 of 44,902 |
| How often did the **clicked item’s** Hit@10 or NDCG@10 change? | 371 of 44,902 |

Of those 371 clicks, **35 gained a hit, 35 lost a hit** and 301 changed only in discounted gain. A change anywhere in the list can leave the clicked item untouched. Each click counts once, even if its list appears again. The two tasks have different numbers of clicks, so their equally weighted mean can move even when total hits balance.

## Use your own data

For the same two-rule comparison, put [map.csv](examples/end_to_end/map.csv), [counts.csv](examples/end_to_end/counts.csv) and [clicks.jsonl](examples/end_to_end/clicks.jsonl) in a private directory. Replace the sample rows with your item IDs, exposure counts from **before** the evaluation window and candidate code log probabilities for each click.

```sh
python3 -I -B examples/end_to_end/run.py --input /path/to/private-data --k 10
```

You can use a two-column `item_id,sid` map when all counts belong to one dataset. Match the code depth in the map to the codes returned by the retriever.

Check target coverage before interpreting hit changes. Keep clicks whose code was missed. The [input guide](examples/end_to_end/README.md#use-your-own-retriever) covers multiple clicks, empty candidate lists, unseen members and exporting the joined rows. The example fixes smoothing for clarity. Table 4 selects it on validation data.

| If you already have… | Start here |
| --- | --- |
| A mapping and two counts per item | [Find codes with different leaders and calibrate against count-matched references](docs/COUNT_REFERENCE_CALIBRATION.md) |
| A mapping and timestamped exposures | [Compare pooled and task-specific forecasts, then test the effect of catalog filtering](docs/CATALOG_AND_RANKING.md#table-3-with-your-own-data) |
| Code probabilities and both sets of item shares | [Score your own beams directly](docs/CATALOG_AND_RANKING.md#score-your-own-beams) |
| Scores for a fixed set of items | [Check coverage and metrics on paired targets](docs/BRING_YOUR_OWN_DATA.md#3-attach-predictions-or-test-pooling) |

## Reproduce the paper

Start with the [quickstart and installation options](ARTIFACT_QUICKSTART.md). To verify a fresh download before installing anything, run `python3 -I -B scripts/validate_release.py --strict`. Look for `PASS_PUBLIC_RESOURCE_SMOKE`.

| Paper result | Included in the download | Rebuild from licensed inputs |
| --- | --- | --- |
| Figure 2 and Table 2 · Within-code traffic | [275-item case and weighting](analysis/comparisons/README.md) · [Check six rows from saved draws](ARTIFACT_QUICKSTART.md#1-verify-table-2-from-the-release) | [Eight adapted maps](data/adapted_maps/README.md) and [one native GenSAR prefix](ARTIFACT_QUICKSTART.md#2-replay-qilin-gensar-shared-prefix-calibration-from-public-inputs) |
| Table 3 · Later exposures | [Two windows and ten adjusted intervals](analysis/reuse_validation/results/two_window_sensitivity/TWO_WINDOW_SENSITIVITY.csv) | [Qilin request extraction and forecasting](analysis/reuse_validation/README.md) with [native maps](data/native_exports/README.md) |
| Table 4 · Click recovery | [Per-task and daily counts](reports/comparisons/rank_clicks.json) · [Read the metrics](docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar) | [Replay both days on KuaiSAR](docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar) |

The [UniSAR example](analysis/model_reuse/REPLAY.md) measures target coverage on 166,981 fixed-candidate requests. It uses separate [checkpoint assets](https://github.com/jdding/SIDDuet/releases/tag/v0.2.4). The Table 4 results concern logged clicks under a count-based retriever. They establish no online engagement gain.

## Scope and reuse

- **Coverage.** The paired catalogs contain 97,729 KuaiSAR and 20,540 Qilin items. See [methods and mapping names](docs/METHOD_COVERAGE.md), [provider preprocessing](docs/PREPROCESSING_PROTOCOL.md) and [CPU costs](ARTIFACT_QUICKSTART.md#measured-cpu-runtime-and-memory).
- **Related tools.** [SIDInspector](docs/RELATION_TO_SIDINSPECTOR.md) examines a mapping’s utilization, aliasing and alignment. SIDDuet adds observations from two tasks and checks what changes on later requests.
- **Rights and privacy.** Code is MIT. Documentation and aggregate summaries are CC BY 4.0. Qilin exports are Apache-2.0. KuaiSAR maps and the optional UniSAR checkpoint are CC BY-NC-SA 4.0. Raw logs, queries and user histories stay with the providers. See [LICENSE](LICENSE) and [data terms](docs/ETHICS_AND_LICENSE.md).
- **Version history.** The [v0.6.2 change history](CHANGELOG.md) records the December updates to the interactive demo, input examples and installation instructions. The maps and results match the [13 December snapshot](https://github.com/jdding/SIDDuet/tree/8ac3e68455e2d0e95b22544dffe88d2b7732c54a). Older files retain their RoleMap schema identifiers. [Cite the software](CITATION.cff) · [Report an issue](MAINTENANCE.md).
