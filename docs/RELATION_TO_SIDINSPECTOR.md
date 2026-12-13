# Using SIDDuet with SIDInspector

Suppose two products share an ID. Each has ten exposures. If A has nine search exposures and B has nine recommendation exposures, pooling gives them the same share. The same pooled totals also arise when both products appear five times in each task. The ID map and item totals cannot distinguish these cases.

[SIDInspector v2](https://arxiv.org/html/2606.10375v2) examines the map, including code use, aliasing, co-occurrence and popularity. Its inputs can include metadata and interactions. To follow a shared code across tasks, keep the map and join the search and recommendation counts separately.

| Question | What to run |
| --- | --- |
| Which members account for the difference? | [Inspect the search and recommendation leaders and their shares](COUNT_REFERENCE_CALIBRATION.md#inspect-individual-groups). |
| Could the same split arise from the exposure counts alone? | [Compare with regroupings matched by total count](COUNT_REFERENCE_CALIBRATION.md). |
| Do separate counts help predict later exposures? | [Tune both forecasts, then compare them on held-out users](CATALOG_AND_RANKING.md). |
| Do the forecasts help retrieve clicked items? | [Replay the same code scores and count the hits gained and lost](CATALOG_AND_RANKING.md#score-your-own-beams). |

The [275-item example](../analysis/comparisons/README.md) shows why these questions differ. The quantizer received identical inputs for all 275 items. Their traffic still differed by task. A larger codebook alone cannot distinguish identical inputs, while a change in item shares can change how the items rank.
