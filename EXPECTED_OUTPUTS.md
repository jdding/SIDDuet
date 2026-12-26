# Expected local output

## Check the paper results

From the unpacked directory, run `python3 -I -B analysis/comparisons/verify_results.py --summary`
or `sidduet verify-comparisons --summary` after installation. The report checks shipped
aggregates against the daily and per-task counts. A provider replay starts with licensed
logs and is described in [the comparison guide](analysis/comparisons/README.md).

- Of 755,179 KuaiSAR click rows, 44,902 have a target in the catalog. On 28,974 of
  these rows the target code was among the top 50. On 44,633 catalog rows the top
  ten changed, including changes in order or tie credit. The last two counts overlap.
- Hit@10 or NDCG@10 changed for 371 clicked targets. Only NDCG changed for 301.
  Search gained 3 hits and lost 1. Recommendation gained 32 and lost 34. The 35
  gains and 35 losses cancel in raw counts. Averaging the two task rates gives
  Hit@10 of 0.4980% with pooled shares and 0.5011% with task-specific shares.
- Exposure log loss fell by 2.92% and 2.67% on the two KuaiSAR days. On Qilin,
  the GenSAR shared prefix gained 0.008504 nats over four hours. Selecting groups
  by high divergence reached 2,888 requests compared with 2,372 expected at random.
  The interval for its loss advantage over random selection includes zero.

Omit `--summary` to get JSON. Look for `ranking.totals` (click rows),
`ranking.total_changes` (clicked targets) and `ranking.target_changes` (by task).

## Verify the package

Run `python3 -I -B scripts/validate_release.py` or `sidduet validate`.
The validator checks the SHA-256 and size of each declared file. Missing or
modified files fail validation. Extra local files and folders such as `.DS_Store`
and `.venv/` are named on stderr and skipped. To reject extra paths in a fresh
archive, run `python3 -I -B scripts/validate_release.py --strict`. Both modes
exclude the root Git metadata and generated `outputs/` directory.

```text
PASS_PUBLIC_RESOURCE_SMOKE
wrote outputs/public_resource_smoke_result.json
```

The summary must have `status: pass` and empty issue lists.
`outputs/interface_contract_checks.json` lists the executed positive and
rejection checks; every `passed` field must be true. The synthetic topology has
eight items in four cells, admission join coverage 1.0, 16 within-code diagnostic
units, and eight fixed-candidate evaluation units. See `ARTIFACT_QUICKSTART.md`
for the output files and the limits of this synthetic replay.
