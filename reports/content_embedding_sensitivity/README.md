# Content/Metadata-Only Embedding Sensitivity Check

The six adapted maps use training-period recommendation features and catalog metadata. The two additional maps use a hashed TF-IDF representation of content and metadata, projected to 64 dimensions by SVD and quantized by two layers of residual k-means. See [the map builder](../../scripts/build_content_only_maps.py).

| Dataset | Collision groups | Metric | Observed | Band-matched mean (p) | Exact-total mean (p) |
| --- | ---: | --- | ---: | --- | --- |
| KuaiSAR | 25,347 | Equal-group JSD | 0.128 | 0.131 (0.001) | 0.131 (0.001) |
| KuaiSAR | 25,347 | Item-weighted JSD | 0.153 | 0.157 (0.001) | 0.157 (0.001) |
| KuaiSAR | 25,347 | Equal-group disjoint leaders | 34.14% | 34.98% (0.002) | 35.01% (0.001) |
| Qilin | 3,880 | Equal-group JSD | 0.066 | 0.068 (0.007) | 0.068 (0.016) |
| Qilin | 3,880 | Item-weighted JSD | 0.072 | 0.076 (0.002) | 0.076 (0.004) |
| Qilin | 3,880 | Equal-group disjoint leaders | 18.43% | 19.36% (0.067) | 19.76% (0.004) |

## Takeaway

Mean allocation JSD is below both count-matched references on both content-only maps. The relative gaps are 2.6% to 3.8% across the two references. The comparison with behavior-based maps also changes the members of shared codes. In the [matched RQ check](../../analysis/comparisons/README.md), the KuaiSAR difference persists and the order reverses in a small Qilin subset. The results describe fixed maps and do not isolate the effect of behavior.

Full unrounded metrics are in [RESULTS.json](RESULTS.json) and [RESULTS.csv](RESULTS.csv); the derived maps are shipped in `data/adapted_maps/{kuaisar,qilin}_content_rq.csv.gz`.
