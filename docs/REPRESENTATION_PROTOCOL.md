# Representation protocol

Each input specifies item identifiers, the shared item universe, the level of the code being inspected and the available evidence. A map supports inspection of its groups. Ranking evaluation additionally requires candidate scores, while forecasting requires timed requests.

## Catalog exports

The [native exports](../data/native_exports/README.md) include three complete Qilin item-to-code files and the catalog cohort. These support six views of the codes, including prefixes. The [adapted maps](../data/adapted_maps/README.md) include six behavior-and-catalog mappings and two content-only mappings for KuaiSAR and Qilin. Refer to each directory for provenance, terms and attribution.

The exported maps contain catalog identifiers and codes. This package excludes raw logs, user and request identifiers, queries, histories, embeddings and item-level role-label joins. The optional UniSAR checkpoint is distributed separately. Upstream implementations retain their original terms.

## How the maps were made

For a reuse study, start with the exported codes and fix the catalog and prefix depth. A row in Table 2 describes that particular partition.

* The behavior maps accumulate behavior and catalog features into the same 64 coordinates and L2-normalize each nonzero row. A 16-byte BLAKE2b digest of each UTF-8 feature key gives two little-endian unsigned integers. The first modulo 64 selects the coordinate. Even parity of the second gives a positive sign and odd parity a negative one. Repeated observations add weight before normalization.
* KuaiSAR uses recommendation impressions up to the 80th timestamp percentile of the mapped stream, including user, exposure, action and duration features. Catalog inputs are item type, upload type and four category levels. Qilin uses the provider's recommendation training split, including user, engagement and history features. Catalog inputs include taxonomy, note type and buckets for duration, image count and content length. These features only describe the exported partitions. Neither the vectors nor user histories are distributed.
* Behavior RQ and content-only RQ use two stages of residual k-means with 256 centroids per stage. The filenames containing rq_vae are historical. These RQ adapters have no learned autoencoder. The content-only maps omit behavior.
* The ReSID-GAOQ adapter uses 128 first-level centers, up to 32 second-level centers and 64 final anchors. It assigns distinct final anchors within a parent of at most 64 items. It falls back to the nearest anchor for larger parents. All 101 shared final codes on Qilin arise in four such parents. The separate upstream GAOQ export has unique complete codes.
* Each GRID example used three levels with 32 centroids per level and just two updates at each level. Use these two exports to inspect weighting effects. Their numbers describe those short runs and cannot estimate the behavior of a fully trained GRID system. They remain in the original six-map multiplicity adjustment.
* The Qilin GenSAR export uses the upstream joint tokenizer with separate 64-dimensional catalog and behavior inputs in place of BGE and UniSAR embeddings. Feature validation selected epoch 95 of 100. The semantic and collaborative four-token views share the first two tokens on all 20,540 items. They come from one tokenizer. Forecasts estimate exposures under its fixed grouping.
