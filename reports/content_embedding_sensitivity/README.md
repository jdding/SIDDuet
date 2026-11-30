# Content/Metadata-Only Embedding Sensitivity Check

The six main Table 2 adapted maps use 64-dimensional item embeddings built from training-period recommendation behavior (with catalog metadata fallback). To test whether the observed below-reference allocation divergence is merely an artifact of recommendation-behavior embeddings, `scripts/build_content_only_maps.py` constructs deterministic 64-dimensional content/metadata-only embeddings with **zero** behavioral interactions (no impressions, clicks, likes, views, or user histories), quantized with the same 2-level x 256-codebook residual k-means (`seed = 83`).

- **Qilin inputs (`notes/*.parquet`):** `note_title`, `note_content`, `taxonomy1_id`, `taxonomy2_id`, `taxonomy3_id`, `note_type`.
- **KuaiSAR inputs (`item_features.csv`):** `caption` token IDs, `first..fourth_level_category_id`, `item_type`, `upload_type`.

## Results (1,999 Draws per Reference, Seed 20261104)

| Dataset | Collision groups | Metric | Observed | Band-matched mean (p) | Exact-total mean (p) |
| --- | ---: | --- | ---: | --- | --- |
| KuaiSAR | 25,347 | Equal-group JSD | 0.128 | 0.131 (0.001) | 0.131 (0.001) |
| KuaiSAR | 25,347 | Item-weighted JSD | 0.153 | 0.157 (0.001) | 0.157 (0.001) |
| KuaiSAR | 25,347 | Equal-group disjoint leaders | 34.14% | 34.98% (0.002) | 35.01% (0.001) |
| Qilin | 3,880 | Equal-group JSD | 0.066 | 0.068 (0.007) | 0.068 (0.016) |
| Qilin | 3,880 | Item-weighted JSD | 0.072 | 0.076 (0.002) | 0.076 (0.004) |
| Qilin | 3,880 | Equal-group disjoint leaders | 18.43% | 19.36% (0.067) | 19.76% (0.004) |

## Takeaway

Mean allocation JSD remains significantly below both count-matched references on both KuaiSAR (`p = 0.001`) and Qilin (`p = 0.007` band, `0.016` exact) without using any behavioral features, confirming that the negative direction is not solely an artifact of recommendation-behavior embeddings. At the same time, the relative gap below random regrouping is smaller under pure content features (2.6%–3.9%) than under behavioral embeddings (14.4%–54.9%), showing that recommendation co-occurrence amplifies within-code alignment.

Full unrounded metrics are in [RESULTS.json](RESULTS.json) and [RESULTS.csv](RESULTS.csv); the derived maps are shipped in `data/adapted_maps/{kuaisar,qilin}_content_rq.csv.gz`.
