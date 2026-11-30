# Derived Adapted and Content-Only SID Maps

This directory ships the minimal catalog-key-to-SID mappings needed to independently rebuild all six primary rows of Table 2 (alongside `data/native_exports/` for Table 4 and the seventh GenSAR shared-prefix row in Table 2), plus two zero-behavior content/metadata-only sensitivity maps.

Every `.csv.gz` file contains only three columns: `dataset,item_id,sid`. No user IDs, requests, queries, trajectories, paired counts, contextual labels, raw catalog metadata, or embeddings are included.

| File | Dataset | Role | Items | Unique codes | License |
| --- | --- | --- | ---: | ---: | --- |
| `kuaisar_grid.csv.gz` | KuaiSAR | Table 2 primary (`GRID`) | 97,729 | 4,859 | CC BY-NC-SA 4.0 |
| `kuaisar_rq_vae.csv.gz` | KuaiSAR | Table 2 primary (`RQ-VAE`) | 97,729 | 25,283 | CC BY-NC-SA 4.0 |
| `kuaisar_resid_gaoq.csv.gz` | KuaiSAR | Table 2 primary (`ReSID-GAOQ`) | 97,729 | 15,720 | CC BY-NC-SA 4.0 |
| `qilin_grid.csv.gz` | Qilin | Table 2 primary (`GRID`) | 20,540 | 5,093 | Apache-2.0 |
| `qilin_rq_vae.csv.gz` | Qilin | Table 2 primary (`RQ-VAE`) | 20,540 | 14,040 | Apache-2.0 |
| `qilin_resid_gaoq.csv.gz` | Qilin | Table 2 primary (`ReSID-GAOQ`) | 20,540 | 20,390 | Apache-2.0 |
| `kuaisar_content_rq.csv.gz` | KuaiSAR | Content-only sensitivity (`content-rq`) | 97,729 | 42,993 | CC BY-NC-SA 4.0 |
| `qilin_content_rq.csv.gz` | Qilin | Content-only sensitivity (`content-rq`) | 20,540 | 14,778 | Apache-2.0 |

## Independent Table 2 Replay

With local licensed Qilin Parquet files or KuaiSAR CSV files, run `sidduet replay-table2` (which supports `.csv.gz` maps directly via `scripts/sid_map_io.py`):

```sh
# Rebuild all three Qilin adapted Table 2 rows (plus optional content-only sensitivity)
sidduet replay-table2 \
  --dataset qilin \
  --provider-root /path/to/qilin/snapshot \
  --include-content-sensitivity \
  --out-json /tmp/qilin_table2.json \
  --out-csv /tmp/qilin_table2.csv

# Rebuild all three KuaiSAR adapted Table 2 rows (plus optional content-only sensitivity)
sidduet replay-table2 \
  --dataset kuaisar \
  --provider-root /path/to/KuaiSAR_final \
  --include-content-sensitivity \
  --out-json /tmp/kuaisar_table2.json \
  --out-csv /tmp/kuaisar_table2.csv
```

To rebuild the seventh row (Qilin GenSAR shared two-token prefix), run `sidduet replay-qilin`. See [NOTICE.md](NOTICE.md) and [PROVENANCE.json](PROVENANCE.json) for hashes and upstream license terms.
