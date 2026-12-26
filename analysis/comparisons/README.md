# SIDDuet results and replay instructions

[Table 3 with your own map and Table 4 with KuaiSAR](../../docs/CATALOG_AND_RANKING.md). Try the six-item example, inspect fixed and retuned losses and reproduce the click ranking comparison.

## Check the comparisons without provider files

From the unpacked root, run either command with Python 3.10 or newer. The second command uses the editable installation described in the [quickstart](../../ARTIFACT_QUICKSTART.md).

```sh
python3 -I -B analysis/comparisons/verify_results.py --summary
sidduet verify-comparisons --summary
```

Omit `--summary` for JSON. See [expected totals and units](../../EXPECTED_OUTPUTS.md) and the [three-file ranking example](../../examples/end_to_end/README.md).

The verifier reads saved group statistics and 1,999 per-draw aggregate rates. It recomputes the weighting comparisons, small-group summaries, reach under uniform group selection, gains over random selection, the change in the task gap and daily event averages. Counts and confidence limits from the study remain fixed. Rebuilding the data from individual observations requires the provider files described below.

| Paper location | Check | Input or result |
| --- | --- | --- |
| Section 3.1 and Table 2 | Weight shared codes equally, by item count or by traffic | [Observed statistics](../../reports/diagnostics_mc1999_20261020/MC1999_RESULTS.json) and [GRID leader draws](../../reports/comparisons/grid_leader_draws.json) |
| Section 3.2 | Compare two residual quantizers on matched items | [KuaiSAR](../../reports/comparisons/kuaisar_matched.json) and [Qilin](../../reports/comparisons/qilin_matched.json) |
| Section 3.3 and Figure 2 | Trace the 275 members to the inputs of the adapter | [Feature and allocation summary](../../reports/comparisons/kuaisar_case.json) |
| Section 4, eligibility | Change in the task gain gap | [Qilin contrasts](../../reports/comparisons/eligibility.json) |
| Section 4, later days | Follow a fixed map across two days | [KuaiSAR event counts and gains](../../reports/comparisons/kuaisar_days.json) |
| Section 4 and Table 3 | Compare forecasts on the same later requests | [Ten adjusted intervals](../reuse_validation/results/two_window_sensitivity/TWO_WINDOW_SENSITIVITY.csv) |
| Section 4, group selection | Compare above-median training JSD with a uniform sample of equally many groups | [Reach, gains and adjusted intervals](../../reports/comparisons/selection.json) |
| Section 4 and Table 4 | Count changes in candidate credit, clicked items and hits on a fixed top 50 | [Daily and per-task counts](../../reports/comparisons/rank_clicks.json) · [Replay and units](../../docs/CATALOG_AND_RANKING.md#table-4-on-kuaisar) |
| UniSAR example | Compare UniSAR scores for all targets and paired targets | [Per-task results](../../reports/model_reuse/coverage.csv) |

## KuaiSAR GRID and the unit of analysis

The question is whether the search and recommendation leaders of a code have any members in common. A tie counts as agreement when the two sets overlap. Each weighting scheme gives the same code-level indicator a different weight. Only shared codes enter the denominator.

| Weight per code | Disjoint leaders | Exact-total reference | Two-sided p | Mean JSD | Exact-total JSD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal | 60.60% | 62.44% | 0.001 | 0.132 | 0.154 |
| Number of members | 92.19% | 91.28% | 0.112 | 0.212 | 0.239 |
| Search plus recommendation observations | 95.56% | 95.69% | 0.666 | 0.247 | 0.350 |

Groups of two to five members account for 1,473 of 3,462 shared codes and 4,524 of 96,332 items in those codes. Combining the archived size-2 and size-3–5 bins with equal weight per code gives 29.46% disjoint leaders and 34.40% under the exact reference. This explains why the choice of weighting matters. The estimated difference under item weighting changes sign, with considerable uncertainty.

The verifier uses the original exact-total draws for a short KuaiSAR GRID run (two updates per level) (seed 20263018). It doubles the smaller of the two inclusive tail probabilities with the observed sample added once to each tail, capped at 1. These weighting comparisons are descriptive sensitivity checks. The [separate provider replay](../../reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv) uses another random stream. In Table 2 the [BH and BY corrections](../../reports/diagnostics_mc1999_20261020/COMPARISON.csv) apply to the six adapted JSD tests separately for each reference. The adjusted p-values are 0.001 and 0.00245. For [Qilin content-only leader disagreement](../../reports/content_embedding_sensitivity/RESULTS.csv), the two-sided p-values are 0.067 under the band reference and 0.004 under exact totals.

## When does changing the catalog change the answer?

The Qilin two-token GenSAR prefix gives two answers to the question of which task gains more. The original replay starts from the retrospective paired catalog. The restricted replay keeps only items exposed in both streams before each cutoff. We rebuild groups and request weights, refit and tune the two predictors under each rule.

| Four-hour catalog | Items | Scored search / rec. requests | Search gain | Rec. gain | Mean gain |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full paired | 20,540 | 1,524 / 3,195 | .001635 | .015372 | .008504 |
| Both tasks before cutoff | 6,217 | 401 / 657 | .020895 | .007331 | .014113 |

A gain is a reduction in log loss, in nats. The change in search gain minus recommendation gain is .02730 [.01408, .04097] over four hours and −.04505 [−.12904, .03350] over 91 minutes. We sample users with replacement from the original scored population within each window. Each user gets the same multiplicity across the two tasks and both rules. Point estimates include all requests scored under the respective rule. Intervals use the 1.25th and 98.75th percentiles of 10,000 draws with fixed fits, adjusting for two windows. This post hoc comparison varies both the scored population and its predictors.

## Two later days on KuaiSAR

The fixed behavior RQ map uses recommendation features through 2023-05-28 at 16:41 UTC+8 (1685263312937.6 ms). We retain items observed in both logs before 20:00 on May 28. Of 80,899 eligible items, 70,125 share a code with another eligible item. We count every mapped row from each log, including terminal recommendation rows. A row contributes one loss if its code still has multiple members. These events have different units from the request averages on Qilin and from the next-item filter in Table 2.

We estimate counts before 20:00 and use the last four hours on May 28 to choose the two rules on the Qilin grid. The equal-task pool and shrinkage both use concentration 0.1. We freeze both choices and refresh counts at midnight using all earlier rows. May 29 and 30 are the two complete days left in this snapshot. The 31st ends partway through the day. The original map and catalog metadata remain retrospective.

| Day | Scored / mapped events | Search gain | Rec. gain | Mean gain [interval] |
| --- | ---: | ---: | ---: | ---: |
| May 29 | 44,736 / 75,949 | .08682 | .10634 | .09658 [.08678, .10682] |
| May 30 | 34,708 / 61,230 | .06984 | .09696 | .08340 [.07314, .09395] |

Each daily estimate gives equal weight to both tasks. We resample users jointly across tasks within each day, keeping both fits fixed. Intervals use the same percentile rule as above with two days as a separate family. These are follow-up estimates on recorded exposures.

## Run the two follow-ups

Use the same Qilin inputs described below and set K to the directory containing src_inter.csv and rec_inter.csv. Python 3.12, NumPy 2.3.5 and PyArrow 21.0.0 were used for the replays. Run both from the repository root. The commands print aggregate JSON.

~~~sh
python analysis/comparisons/eligibility.py --first-inputs "$FIRST" --additional-inputs "$ADDITIONAL"
python analysis/comparisons/kuaisar_days.py "$K"
~~~

## If candidate code scores are available

The optional [joint scoring adapter](joint_scores.py) takes one JSON object per request. See [the synthetic input](synthetic.jsonl). Supply a task, one target and a list of distinct codes with their log probabilities. For each code list all eligible members once, with separate positive conditional probabilities for the pooled rule and the request's task. Each set must sum to one within its code. Keep the code probabilities and member set fixed across rules.

~~~sh
python3 -I -B analysis/comparisons/joint_scores.py analysis/comparisons/synthetic.jsonl --k 1
~~~

The example has two codes with probabilities .6 and .4. Replacing the first code's .75/.25 split with .5/.5 lets the second code's sole item move ahead of both members. The script ranks all supplied members by the sum of the two log probabilities. Empty candidate sets and missing targets count as misses. Hit rate and single-target NDCG average over exact ties. The [two-task example and schema](../../docs/CATALOG_AND_RANKING.md#score-your-own-beams) show how to use your own candidates. The KuaiSAR tables report aggregate results from a count retriever. Individual beams stay local.

## Qilin GenSAR and selection reach

One request can expose multiple members of one code and multiple codes. Count it once if it touches any selected group. For each scored request let m be the number of distinct eligible groups it contains. With K out of N eligible groups drawn uniformly without replacement, the probability of touching at least one is

```text
1 - C(N - m, K) / C(N, K)
```

Here C denotes a binomial coefficient, with zero choices when K exceeds the available number. The verifier sums these probabilities using a histogram of m. It sums actual hits from a second histogram. Both histograms include only aggregate counts. Forecast loss retains the original request weights and equal weighting across tasks.

| Window | K / N | Scored requests | High-JSD reach | Expected random reach | Gain over random [adjusted interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| 91 minutes | 1,121 / 2,243 | 1,595 | 751 | 649.77 | +0.032 [−6.411, 6.205] |
| 4 hours | 1,436 / 2,872 | 4,719 | 2,888 | 2,372.00 | −0.791 [−1.985, 0.441] |

Gains are reductions in log loss in units of 10⁻³ nats. Relative to pooling, the high-JSD rule and the expected random policy save 2.914 and 2.882 in the short window. In four hours they save 2.709 and 3.501. The table subtracts the unrounded random gain from the unrounded high-JSD gain. Group budgets are equal and the requests reached can differ. This post hoc check uses the two existing windows. It does not establish that the two policies are equivalent. The number reached here is distinct from the number of requests with a paired target in the UniSAR example.

## Interpreting the remaining checks

**Matched RQ.** Both maps use two residual k-means layers with 256 centers each. The behavior map uses recommendation observations plus metadata. The content map uses hashed TF-IDF and a 64-dimensional SVD. The maps differ in several ways, including who shares a code. The matched analysis compares existing maps and does not estimate a causal effect of behavior. See the [fixed analysis protocol](RQ_PROTOCOL.md) for the matching algorithm and exact-total reference.

| Dataset | Paired catalog | In collisions in both maps initially | After iterative removal | Matched items | Behavior RQ below reference | Content RQ below reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KuaiSAR | 97,729 | 71,385 | 65,577 | 7,735 | 23.3% | 4.8% |
| Qilin | 20,540 | 4,855 | 355 | 182 | 15.2% | 21.9% |

Each matched item receives the JSD of its entire retained group, including unmatched co-members. The matched comparison weights items equally. Table 2 weights groups equally on each full paired catalog. On Qilin the two gaps are 28.8% and 3.4% for the full maps. Averaging over all 355 retained items gives 15.2% and 12.3%. Only 182 items match, and the order reverses among them. The result is sensitive to the comparison population and weighting. If permutations also match the item's training-support bin, the gaps are 13.3% vs. 3.6% for KuaiSAR and 14.9% vs. 18.0% for Qilin. The JSON files include both references and both summaries on the retained catalog. A positive shortfall means the reference exceeds the observed JSD. Monte Carlo standard errors describe the precision of reference means only.

**KuaiSAR.** The fixed group matches the archived [membership digest](../../reports/v2/fixed_275_case.json). Through the 80th percentile of recommendation timestamps on the paired catalog, all 275 members have zero support. Their item type, upload type and four category fields are identical. The implementation reconstructs the 64-dimensional vectors for these zero-support items. Their equality was also checked against the original tensor. Only 32 of 9,204 groups consist entirely of items without such training observations. The 514 and 1,413 observed counts use the wider paired-count protocol. The JSD bars sum item contributions to the full 275-way calculation. Collapsing the gray row before scoring changes the statistic.

**GenSAR.** On two previously analyzed windows, we compute unsmoothed training JSD from the same request weights as the forecast. Among groups seen in both tasks, we switch only those strictly above the median to the selected task-conditioned estimates. All other groups use pooled estimates. The comparison uses the expected loss of choosing the same number of eligible groups uniformly at random. With K of G groups chosen, this expectation weights each eligible group's gain by K/G. The rule shows no clear advantage in either window. The family of four endpoints covers the two selection contrasts and both existing [training-only eligibility checks](../cohort_sensitivity/README.md). We keep fits and groups fixed in 10,000 paired user bootstrap draws. These intervals are separate from the ten primary intervals in Table 3.

## Reproduction

Run commands from the unpacked root. Python 3.12 with NumPy 2.3.5 and PyArrow 21.0.0 supports the provider-based replay. For provider-specific dependencies and local count tables follow [preprocessing](../../docs/PREPROCESSING_PROTOCOL.md). Store raw inputs and generated private files outside the source tree. The commands create new output files. Define K and Q as the local KuaiSAR and Qilin directories, KC and QC as the corresponding count CSV files, and OUT as a new output directory.

```sh
python analysis/comparisons/matched_rq.py --dataset kuaisar --provider "$K" --counts "$KC" --out "$OUT/kuaisar.json"
python analysis/comparisons/matched_rq.py --dataset qilin --provider "$Q" --counts "$QC" --out "$OUT/qilin.json"
python analysis/comparisons/case_inputs.py --provider "$K" --counts "$KC" --out "$OUT/case.json"
```

The optional support CSV accepts the locally archived raw_item_id and behavior_support_train fields instead of a provider directory. No item-level support table is distributed. The KuaiSAR support reader uses all eligible training impressions in the paired catalog, whereas its paired recommendation counts require a labeled next item. Qilin training support comes only from recommendation_train.

For the selection experiment, reconstruct the [first](../reuse_validation/README.md) and [additional](../reuse_validation/SHARED_WINDOW_README.md) windows. Each directory must contain train.jsonl, validation.jsonl and audit.jsonl. The script checks the same input digests as the [eligibility replay](../cohort_sensitivity/INPUTS.json). It fits models on earlier requests and tunes on validation users before reading the audit outcomes.

```sh
python analysis/comparisons/select_groups.py --first "$FIRST" --additional "$ADDITIONAL" --out "$OUT/selection.json"
```

Compare outputs with [the saved aggregates](../../reports/comparisons/). Floating-point results may differ at the last digits. The input and software terms in [Ethics and license](../../docs/ETHICS_AND_LICENSE.md) apply to this release.
