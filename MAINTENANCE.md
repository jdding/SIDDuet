# Maintenance and Sustainability

SIDDuet is maintained publicly at <https://github.com/jdding/SIDDuet>.

## Issue Tracking and Scope

Report adapter errors, numerical reproducibility discrepancies, mapping compatibility issues, schema fixes, and documentation bugs via [GitHub Issues](https://github.com/jdding/SIDDuet/issues). Please include the release tag (`sidduet --version`), exact command, Python/NumPy versions, and a minimal synthetic reproducer; never upload private logs or licensed provider rows. Issues are triaged on a best-effort basis by the repository maintainer, prioritizing correctness bugs and breaking dependency updates.

## Identifying a release

Run `sidduet --version` for the software version and `sidduet validate` to check the files against `PACKAGE_MANIFEST.json` and `CHECKSUMS.sha256`. For an exact citation, record the Git commit or the SHA-256 of the package manifest.

On 26 December 2026 we updated the v0.6.2 tag in place so the paper’s links include the new examples and installation fixes. The [original commit](https://github.com/jdding/SIDDuet/tree/8ac3e68455e2d0e95b22544dffe88d2b7732c54a) and [change history](CHANGELOG.md) identify the earlier snapshots. We withdrew the v0.7.0 and v0.7.1 tags after incorporating their usability improvements into v0.6.2. The optional [UniSAR checkpoint](https://github.com/jdding/SIDDuet/releases/tag/v0.2.4) is unchanged.

On 27 December 2026 we added download retries, clarified the primary forecast in the demo and expanded support for input maps and command help. The [26 December snapshot](https://github.com/jdding/SIDDuet/tree/1c5ceb7b5fe0395e78f8d23606107072db584b8a) remains available by commit.

Protocol changes receive a new protocol identifier. Report a discrepancy with the commit or manifest hash so we can reproduce it with the same files.

## External Dependencies Boundary

Provider datasets (KuaiSAR, Qilin) and upstream model implementations remain external and governed by their original terms. Only the minimal derived catalog code exports (`data/native_exports/` and `data/adapted_maps/`) and self-trained UniSAR checkpoint parts (`v0.2.4`) are distributed under their respective upstream license notices (Apache-2.0 for Qilin, CC BY-NC-SA 4.0 for KuaiSAR).
