#!/usr/bin/env python3
"""Independently rebuild Table 2 rows from provider files (or counts) and shipped maps."""
from __future__ import annotations

import argparse
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ADAPTED = ROOT / "data" / "adapted_maps"
DEFAULT_DRAWS = 1999
DEFAULT_SEED = 20261104

DATASET_MAPS = {
    "qilin": (
        ("grid", "qilin_grid.csv.gz"),
        ("rq-vae", "qilin_rq_vae.csv.gz"),
        ("resid-gaoq", "qilin_resid_gaoq.csv.gz"),
    ),
    "kuaisar": (
        ("grid", "kuaisar_grid.csv.gz"),
        ("rq-vae", "kuaisar_rq_vae.csv.gz"),
        ("resid-gaoq", "kuaisar_resid_gaoq.csv.gz"),
    ),
}

CONTENT_MAPS = {
    "qilin": ("content-rq", "qilin_content_rq.csv.gz"),
    "kuaisar": ("content-rq", "kuaisar_content_rq.csv.gz"),
}


def run_script(script: str, *args: str) -> None:
    subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "scripts" / script), *args],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("qilin", "kuaisar"), required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--provider-root",
        type=Path,
        help="Local Qilin snapshot (PyArrow) or KuaiSAR_final (pandas). Install .[provider].",
    )
    group.add_argument(
        "--role-counts",
        type=Path,
        help="Paired counts CSV. Requires only NumPy (.[calibration]).",
    )
    parser.add_argument(
        "--include-content-sensitivity",
        action="store_true",
        help="Also calibrate the zero-behavior content/metadata-only SID map.",
    )
    parser.add_argument("--draws", type=int, default=DEFAULT_DRAWS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    args = parser.parse_args()

    modules = ["numpy"]
    extra = "calibration"
    if args.provider_root is not None:
        extra = "provider"
        modules.append("pyarrow" if args.dataset == "qilin" else "pandas")
    missing = [name for name in modules if find_spec(name) is None]
    if missing:
        parser.error(
            f"{args.dataset} replay needs {', '.join(missing)}. "
            f"Run python -m pip install -e '.[{extra}]' in the SIDDuet checkout."
        )
    if args.out_json.exists() or args.out_csv.exists():
        parser.error("outputs must use fresh paths")

    maps = list(DATASET_MAPS[args.dataset])
    if args.include_content_sensitivity:
        maps.append(CONTENT_MAPS[args.dataset])

    with tempfile.TemporaryDirectory(prefix=f"sidduet-replay-{args.dataset}-") as tmp:
        tmp_dir = Path(tmp)
        if args.role_counts is not None:
            counts_path = args.role_counts
        elif args.dataset == "qilin":
            counts_path = tmp_dir / "qilin_role_counts.csv"
            run_script(
                "materialize_qilin_role_counts.py",
                "--qilin-root", str(args.provider_root),
                "--out-counts", str(counts_path),
                "--out-summary", str(tmp_dir / "qilin_counts_summary.json"),
            )
        else:
            counts_path = tmp_dir / "kuaisar_role_counts.csv"
            run_script(
                "materialize_kuaisar_role_counts.py",
                "--kuaisar-root", str(args.provider_root),
                "--out-counts", str(counts_path),
                "--out-summary", str(tmp_dir / "kuaisar_counts_summary.json"),
            )

        cal_args = [
            "--role-counts", str(counts_path),
            "--draws", str(args.draws),
            "--seed", str(args.seed),
            "--out-json", str(args.out_json),
            "--out-csv", str(args.out_csv),
        ]
        for name, rel in maps:
            cal_args.extend(["--sid-map", f"{name}={ADAPTED / rel}"])
        run_script("calibrate_task_allocation.py", *cal_args)

    print(f"PASS_TABLE2_REPLAY_{args.dataset.upper()}")


if __name__ == "__main__":
    main()
