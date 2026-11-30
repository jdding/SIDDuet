# Sources and License Notices

The derived item-to-SID maps in this directory retain their respective upstream dataset terms and carry only catalog item identifiers and derived discrete code tokens (`dataset,item_id,sid`). They exclude raw user logs, user IDs, query text, trajectories, counts, labels, raw metadata, and dense embeddings.

## Qilin derived maps (`qilin_*.csv.gz`) — Apache-2.0

- Upstream dataset: Qilin (THUIR / RED-Search), <https://huggingface.co/datasets/THUIR/Qilin> (revision `2d79000cef450b99f6423357ce86e5c132d32dd5`).
- Citation: Jia Chen et al., *Qilin: A Multimodal Information Retrieval Dataset with APP-level User Sessions*, SIGIR 2025.
- License retained: Apache-2.0 (see [LICENSE-QILIN.txt](LICENSE-QILIN.txt)).

## KuaiSAR derived maps (`kuaisar_*.csv.gz`) — CC BY-NC-SA 4.0

- Upstream dataset: KuaiSAR, <https://kuaisar.github.io/> (official Zenodo release).
- Citation: Zhongxiang Sun et al., *KuaiSAR: A Unified Search And Recommendation Dataset*, CIKM 2023.
- License retained: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (see [LICENSE-CC-BY-NC-SA-4.0.txt](LICENSE-CC-BY-NC-SA-4.0.txt)), matching the upstream dataset ShareAlike requirement and the optional UniSAR checkpoint terms.
