# Derived Adapted and Content-Only SID Maps

These eight mapped catalogs and the GenSAR prefix under data/native_exports provide all nine rows of Table 2. The [map guide](../../docs/REPRESENTATION_PROTOCOL.md) describes the inputs and limits of each export. Both GRID rows are short-run illustrations.

Every `.csv.gz` file contains only three columns: `dataset,item_id,sid`. No user IDs, requests, queries, trajectories, paired counts, contextual labels, raw catalog metadata, or embeddings are included.

| File | Dataset | Role | Items | Unique codes | License |
| --- | --- | --- | ---: | ---: | --- |
| `kuaisar_grid.csv.gz` | KuaiSAR | GRID illustration (six updates) | 97,729 | 4,859 | CC BY-NC-SA 4.0 |
| `kuaisar_rq_vae.csv.gz` | KuaiSAR | Table 2 (Behavior RQ) | 97,729 | 25,283 | CC BY-NC-SA 4.0 |
| `kuaisar_resid_gaoq.csv.gz` | KuaiSAR | Table 2 (`ReSID-GAOQ`) | 97,729 | 63,351 | CC BY-NC-SA 4.0 |
| `qilin_grid.csv.gz` | Qilin | GRID illustration (six updates) | 20,540 | 4,946 | Apache-2.0 |
| `qilin_rq_vae.csv.gz` | Qilin | Table 2 (Behavior RQ) | 20,540 | 14,040 | Apache-2.0 |
| `qilin_resid_gaoq.csv.gz` | Qilin | Table 2 (`ReSID-GAOQ`) | 20,540 | 20,390 | Apache-2.0 |
| `kuaisar_content_rq.csv.gz` | KuaiSAR | Content-only sensitivity (`content-rq`) | 97,729 | 42,993 | CC BY-NC-SA 4.0 |
| `qilin_content_rq.csv.gz` | Qilin | Content-only sensitivity (`content-rq`) | 20,540 | 14,778 | Apache-2.0 |

## Interpreting the map names

The six adapted maps use 64-dimensional vectors with training-period recommendation features and catalog metadata. Metadata contributes to all items. An item with no training observations uses metadata alone. The two content maps instead use TF-IDF and SVD on content and catalog fields.

- The legacy filenames containing rq_vae and the rq-vae analysis key refer to two-level residual k-means on fixed vectors, with 256 centers per level. No autoencoder was trained for these maps.
- The GRID maps use RQ k-means checkpoints from six-step execution tests. Their purpose is to compare observed traffic on a fixed map.
- The ReSID-GAOQ adapter assigns distinct final anchors within parent groups of at most 64 items. For larger groups it assigns the nearest anchor to each residual. On Qilin all 101 collisions come from four such parent groups. The separately supplied native Qilin GAOQ export has unique full codes.

Unique codes include singletons. The Groups column in Table 2 counts only codes with two or more items. See the [matched comparison](../../analysis/comparisons/README.md) for the effect of changing this population.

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

To rebuild the Qilin GenSAR shared two-token prefix row, run `sidduet replay-qilin`. See [NOTICE.md](NOTICE.md) and [PROVENANCE.json](PROVENANCE.json) for hashes and upstream license terms.
