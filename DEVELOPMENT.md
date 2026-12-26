# Development

Runtime dependencies are listed per workflow. The synthetic command needs only the
standard library; real-model and provider workflows have their own pinned environments.

Source layout uses Ruff 0.14.1 with `ruff.toml` (100 columns, Python 3.9 syntax).
The byte-bound canonical `scripts/build_role_topology.py` is intentionally excluded
from mechanical formatting. Its algorithm and source identity are fixed by the v2 references.

Before changing code, run the relevant checks from the root:

```sh
python3 -I -B scripts/validate_release.py
python3 -B -m unittest discover -s tests
python3 -I analysis/model_reuse/test_checkpoint_assembly.py
python3 analysis/model_reuse/test_count_import.py
python3 analysis/model_reuse/test_score_contract.py
```

With the optional NumPy analysis environment, also run
`python3 -m unittest discover -s analysis/reuse_validation -p test_allocation_forecast.py`.
The diagnostic extension README lists its fabricated-data checks; the real UniSAR replay
checks the pinned provider/source/checkpoint inputs and original prediction hashes.

After changing a demo input or its Python calculations, refresh the saved preview.

```sh
python3 -I -B demo/browser_example.py --preview > demo/preview.json
```

The demo test compares the preview to a fresh run. Check the hosted and local interfaces at narrow and wide widths, including a failed Python download followed by a retry.

Generated outputs, provider data and caches stay outside Git. Update the release manifest
and checksums when source changes. For future published corrections, use a new tag and keep the existing tags fixed. See [the v0.6.2 update](CHANGELOG.md) for the original commit and archive checksum.
