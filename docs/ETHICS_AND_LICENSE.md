# Ethics and License

SIDDuet collected no new user data, recruited no participants, and ran
no intervention. The 100-row manual audit evaluates derived taxonomy labels,
not people. We make no new claim about upstream consent or institutional-review
status; those remain with the providers and each user's institution.

KuaiSAR must be obtained from its official project page and linked Zenodo
record; the provider page states CC BY-NC-SA 4.0. Qilin must be obtained from
its official repository and linked Hugging Face release. The repository code is
presented under MIT, but that code license is not treated as a grant to
redistribute raw Qilin user logs. Users must follow the provider data card,
access terms, and any institutional secondary-use review.

The public release exposes code, schemas, aggregate summaries, reproducibility
metadata, fabricated fixtures, and a bounded hashed sample. Hashing is not
treated as a general anonymization guarantee. The sample omits raw join keys
and SID tokens and is reviewed as derived data. Raw trajectories, query text,
other full item-level SID maps, full topology joins, full evaluation rows,
checkpoints, embeddings, and remote logs remain excluded.

Provider and preprocessing references:

- KuaiSAR: https://kuaisar.github.io/
- Qilin: https://github.com/RED-Search/Qilin
- JDsearch: https://github.com/rucliujn/JDsearch (follow its original data terms)
- Deterministic local transformation: `docs/PREPROCESSING_PROTOCOL.md`

## Approved minimal catalog exports

Two minimal catalog-key-to-code directories are included so the seven behavior-based rows of Table 2, the temporal replays, and the content-only embedding sensitivity check can be independently rebuilt from provider files without releasing raw logs or dense embeddings:

1. [data/native_exports](../data/native_exports/README.md): three 20,540-item Qilin native code maps (`gensar_semantic.csv`, `gensar_collaborative.csv`, `gaoq_complete.csv`) and item-ID-only cohort under Qilin Apache-2.0 terms.
2. [data/adapted_maps](../data/adapted_maps/README.md): six minimal gzipped adapted maps (`GRID`, `residual k-means`, `ReSID-GAOQ`) plus two zero-behavior content/metadata-only sensitivity maps (`content-rq`) containing only `dataset,item_id,sid`. Qilin maps retain Apache-2.0; KuaiSAR maps retain KuaiSAR's CC BY-NC-SA 4.0 ShareAlike terms and attribution.

None of these files contain request, user, session, query, trajectory, count, contextual-label, raw-metadata, or embedding data. Raw logs, full topology joins, and upstream implementation source code remain excluded.


## Research assistance

OpenAI Codex assisted protocol design, implementation, analysis scripts and documentation. The authors are responsible for the resource and its claims. Labels are derived by the documented provider-field rules. Numerical checks use fixed source/input hashes, synthetic controls and full fixed-checkpoint prediction replay; no LLM-generated label judgments are treated as observed data.
