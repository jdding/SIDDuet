# Changelog

## 0.6.2 · Maintenance on 27 December 2026

- The demo retries interrupted downloads, keeps a working preview available, and stops on a checksum mismatch. The Qilin table labels the primary view explicitly.
- The ranking example accepts either a two-column map or a map with an explicit dataset. Subcommand help works without the optional numerical packages.
- The maps, ranking rules and published results are unchanged. For the preceding snapshot, see [commit 1c5ceb7](https://github.com/jdding/SIDDuet/tree/1c5ceb7b5fe0395e78f8d23606107072db584b8a) and its [file checksums](https://github.com/jdding/SIDDuet/blob/1c5ceb7b5fe0395e78f8d23606107072db584b8a/CHECKSUMS.sha256). Its tag ZIP had SHA-256 `f4ce09abe4294b5e1f26c1dc72f59d69abc1a997b0768383c26e64ccf5490211`.

## 0.6.2 · Paper package updated on 26 December 2026

We moved the v0.6.2 tag to include the usability changes from 0.7.0 and 0.7.1 at the links cited in the paper. The CLI, documentation and live demo now use v0.6.2. The released maps, evaluation protocols and paper results are unchanged.

- Try the [interactive rankings](https://jdding.github.io/SIDDuet/) or run the [three-file example](examples/end_to_end/README.md) locally. The [six-item forecast example](docs/CATALOG_AND_RANKING.md#table-3-with-your-own-data) uses the same six items as before.
- The provider install now includes pandas. The default validator reports extra local files and `--strict` rejects them. Both modes reject changes to released files.
- For the exact files from 13 December, use [commit 8ac3e68](https://github.com/jdding/SIDDuet/tree/8ac3e68455e2d0e95b22544dffe88d2b7732c54a) and its [checksums](https://github.com/jdding/SIDDuet/blob/8ac3e68455e2d0e95b22544dffe88d2b7732c54a/CHECKSUMS.sha256). The original tag ZIP had SHA-256 `0c32f21828c010d5e3c1aa79e08e6030490d9834930204af59ecefe186d55c24`. GitHub can package the same files differently when downloading by commit.

The entries below preserve the earlier releases.

## 0.7.1 — 2026-12-26

- Use `math.fsum` for the two synthetic reference means in the demo. On Python 3.10, ordinary summation differed from the Python 3.12 preview by at most 5.56 × 10⁻¹⁷. The preview test allows 10⁻¹⁴ absolute error for those two means and checks every other field exactly. All displayed values, released studies and scoring rules are unchanged.

## 0.7.0 — 2026-12-26

- Replay two clicks in the browser. Switch tasks and cutoffs to see how rank, ties, Hit and NDCG change. Explore a saved preview before loading Python, or run the same interface offline.
- Join counts, a catalog and code probabilities in [one local example](examples/end_to_end/README.md). Export the joined inputs to the existing scorer. Read CSV and gzipped CSV maps in the catalog comparison.
- Run `sidduet verify-comparisons --summary` to see which clicks qualify, which lists change and how often the clicked item gains or loses credit.
- Install the provider readers together. Use `sidduet validate --strict` for a fresh archive. Everyday validation warns about extra local files and still fails on missing or altered release files.
- Clarify map licenses, guide readers from the paper tables to the inputs and keep the results, derived maps and [original v0.6.2 snapshot](https://github.com/jdding/SIDDuet/tree/8ac3e68455e2d0e95b22544dffe88d2b7732c54a) intact.

## 0.6.2 — 2026-12-13

- Run the joint scorer from the CLI with a two-task example. Report the number of empty beams and targets in the beam for each task.
- Document the input format, distinguish catalog coverage from code retrieval, and report CPU cost for the KuaiSAR ranking replay. The paper results and released maps are unchanged.

## 0.6.1 — 2026-12-12

- Separate changes to discounted gain from hits gained and lost, both on supplied code scores and in the KuaiSAR replay.
- Report each day’s relative loss reduction and show the per-task hit changes in the demo. All previous estimates are unchanged.

## 0.6.0 — 2026-12-12

- Add compare-catalogs for arbitrary SID maps and two-window smoothing controls.
- Recover clicked items on KuaiSAR using a fixed top-50 code list. Report full and catalog-only results in Table 4. Keep the separate UniSAR coverage example.
- Check the four stages and ranking results from public aggregates in Python and in the browser.

## 0.5.0 — 2026-12-12

- Compare eligibility rules on Qilin with a paired user bootstrap. Add a two-day event replay on KuaiSAR.
- Recompute task contrasts, daily averages, group selection reach and weighting from published aggregates in Python and in the browser.
- Document the map inputs and short GRID runs. Add matched RQ comparisons, a 275-item case and a joint scoring example with synthetic input.
- Align the reference table numbers. Table 2 covers traffic, Table 3 covers forecasts and Table 4 covers paired targets.

## 0.4.4 — 2026-12-03

- Update the software citation and Python package metadata to credit Jiandong Ding, Tiandeng Wu, Shengli Cai, Qianwen Yang, Wanshan Yang, and Luwei Cong, in that order.

## 0.4.3 — 2026-11-30

- Release all six minimal gzipped Table 2 adapted SID maps (`dataset,item_id,sid` only) under `data/adapted_maps/` (Qilin maps Apache-2.0; KuaiSAR maps CC BY-NC-SA 4.0) with transparent `.csv.gz` support in `scripts/sid_map_io.py` and `sidduet replay-table2`, making all seven Table 2 rows independently rebuildable from provider files.
- Add deterministic zero-behavior content/metadata-only SID maps (`scripts/build_content_only_maps.py`) and 1,999-draw calibration sensitivity results (`reports/content_embedding_sensitivity/`) on both KuaiSAR and Qilin.
- Publish exact 1,999-draw Monte Carlo p-values and equal-group/item-weighted/observation-weighted disjoint-leader summaries across all seven Table 2 rows (`reports/diagnostics_mc1999_20261020/LEADER_AND_WEIGHTING_SUMMARY.csv`).
- Align package and citation author metadata (`Jiandong Ding`, `Wanshan Yang`, `Luwei Cong`) with the manuscript while preserving all historical `v0.2.8` summaries, `v0.2.4` checkpoint assets, and prior immutable tags unchanged.

## 0.4.2 — 2026-11-28

- Add `sidduet inspect-groups` for local upper-tail human inspection using the same counts and maps as `calibrate`. Rows report population rank and percentile, group totals, and each task leader’s counts and shares in both tasks.
- Report exact common-item coverage on incomplete maps and require complete coverage before writing results. Both demos show the eight-item group inspection.
- Update the package and citation contact for Jiandong Ding. The scientific results and checkpoint retain their original versions.

## 0.4.1 — 2026-11-24

- Add `--allow-unpaired-targets` (`adapt_method_scores.py`) and `--paired-target-slices` (`evaluate_fixed_candidates.py`) so the live browser and local demos compute paired-target coverage alongside full-test and covered NDCG@10 on the same candidate sets.
- Compare pooled, separate, and shrinkage rules with fixed smoothing strengths (`alpha = beta = 10`) on held-out synthetic counts, and align Table 4 captions with task-conditioned shrinkage selection.
- Report actionable `pip install -e '.[calibration]'` / `'.[provider]'` guidance when running optional CLI subcommands without NumPy or PyArrow.
- Clarify the six saved-draw Table 2 comparisons versus the separate Qilin GenSAR shared-prefix replay across quickstart and demos.
- Preserve all historical study summaries (`v0.2.8`), checkpoint assets (`v0.2.4`), and prior immutable tags (`v0.4.0` and earlier).

## 0.4.0 — 2026-11-23

- Upgrade the zero-install browser demo (`https://jdding.github.io/SIDDuet/`) and local HTTP demo to execute and display all three paper workflows directly: shared-code allocation JSD with interactive member share bars, pure-Python count-matched calibration, live `verify_table2.py` execution, paired-target prediction coverage (Table 3), and pooled vs. task-conditioned forecasting (Table 4 and training-only cohort sensitivity).
- Add standard Python packaging (`pyproject.toml`) and a unified `sidduet` CLI (`verify-table2`, `validate`, `calibrate`, `import-counts`, `replay-qilin`, `demo`) with zero core dependencies.
- Document measured single-CPU runtime and peak RSS benchmarks across Qilin (20,540 items) and KuaiSAR (97,729 items) scales.
- Clarify maintenance governance, sustainability practices, and the boundary relative to `SIDInspector` in top-level documentation.
- Preserve all historical `v0.2.8` study reports, `v0.2.4` checkpoint assets, and backward-compatible script paths unchanged.

## 0.3.0 — 2026-11-19

- Verify all six Table 2 rows from saved aggregate reference draws.
- Add a public-input Qilin replay of the GenSAR two-token prefix.

- Add a general paired-count calibration CLI for user-supplied datasets and maps.
- Average collision-support rank discounts over exact-support ties (diagnostic
  schema v2); topology v2 and fixed-candidate evaluation v3 stay unchanged.
- Reject missing SID values, malformed map rows and duplicate item keys.
- Normalize JSON token-list spelling consistently across map consumers.
- Preserve the published v0.2.8 checkout and all historical scientific results.

## 0.2.8 — 2026-10-26

- Add a standalone replay of training-only item eligibility, preserving both window outcomes, fixed input hashes and the original uncertainty correction.
- Document the exact UTC windows, request-loss calculation and distinction between raw and processed KuaiSAR views.
- Keep the main comparisons, mappings, checkpoint and measurement protocols unchanged.

## 0.2.7 — 2026-10-20

- Rename the toolbox display name to SIDDuet; retain the repository URL, commands and protocol identifiers.

- Clarify the decisions supported by paired coverage, count references and temporal pooling comparisons.
- Extend both paired-count reference simulations to 1999 draws, preserving the original 199-draw streams and all observed statistics.
- Report the larger Monte Carlo mean change in the sparse Qilin/ReSID-GAOQ stratum.
- Clarify that native-map export-time publication flags describe the historical export state.

## 0.2.6 — 2026-10-19

- Add a four-hour Qilin window selected from both tasks' actual calendar coverage before loss evaluation.
- Retain the primary, maps and estimators; report both windows with five- and ten-endpoint uncertainty sensitivities.

- Distinguish package-only analyses from provider-input reconstruction and private-data use.
- Explain the contribution relative to SIDInspector without excluding its interaction probes.
- Add the five-view Bonferroni bootstrap sensitivity, preserving all original fits and primary designation.

## 0.2.5 — 2026-10-19

- Readable source layout and CLI names, with the canonical topology implementation preserved.
- Optional input/code provenance receipts; the earlier flag remains a compatibility alias.
- A browser example that executes the actual Python core on synthetic inputs.
- The v0.2.4 checkpoint remains a separately licensed, fixed download.

## 0.2.4 — 2026-10-19

Initial public RoleMap release.

- Paired-observation topology, tie-preserving v2 protocol and explicit input contracts.
- Configurable count import, supplied-map admission and fixed-candidate score evaluation.
- Current aggregate references for KuaiSAR and Qilin, diagnostic analyses and local demo.
- Fixed Qilin maps and cohort for exposure-allocation replay.
- Real UniSAR prediction case, pinned replay inputs and a separately licensed checkpoint download.
