#!/usr/bin/env python3
"""Build deterministic content/metadata-only SID maps (zero behavioral interactions).

Tests whether SIDDuet's cross-task allocation calibration depends on using
recommendation-behavior item embeddings. Only static catalog content and
taxonomy/category fields are read; all impression, click, engagement, and
interaction features are strictly excluded.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
from importlib.util import find_spec
import io
import json
from pathlib import Path
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np


HASH_DIM = 4096
EMBED_DIM = 64
LEVELS = 2
CODEBOOK_SIZE = 256
KMEANS_ITERS = 25
SEED = 83


def _hash_bucket(token: str) -> tuple[int, float]:
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little")
    bucket = val % HASH_DIM
    sign = 1.0 if ((val >> 32) & 1) == 0 else -1.0
    return bucket, sign


def _iter_qilin_tokens(title: str, content: str, t1: str, t2: str, t3: str, note_type: str) -> list[str]:
    tokens: list[str] = []
    if t1:
        tokens.extend([f"t1:{t1}"] * 4)
    if t2:
        tokens.extend([f"t2:{t2}"] * 4)
    if t3:
        tokens.extend([f"t3:{t3}"] * 3)
    if note_type:
        tokens.append(f"nt:{note_type}")
    text = f"{title or ''} {content or ''}"
    # Keep CJK characters and alphanumeric words; deterministic char bigrams + unigrams.
    cleaned = re.sub(r"\s+", " ", text).strip()[:400]
    for i in range(len(cleaned)):
        ch = cleaned[i]
        if ch.isalnum() or ("\u4e00" <= ch <= "\u9fff"):
            tokens.append(f"u:{ch}")
            if i + 1 < len(cleaned):
                nxt = cleaned[i + 1]
                if nxt.isalnum() or ("\u4e00" <= nxt <= "\u9fff"):
                    tokens.append(f"b:{ch}{nxt}")
    return tokens


def _iter_kuaisar_tokens(row: dict[str, str]) -> list[str]:
    tokens: list[str] = []
    for col, weight in (
        ("first_level_category_id", 4),
        ("second_level_category_id", 4),
        ("third_level_category_id", 3),
        ("fourth_level_category_id", 2),
        ("item_type", 2),
        ("upload_type", 1),
    ):
        val = (row.get(col) or "").strip()
        if val and val not in ("0", "nan", "None", "UNKNOWN", "UNKNOW"):
            tokens.extend([f"{col}:{val}"] * weight)
    cap = (row.get("caption") or "").strip()
    if cap and cap not in ("[]", "0", "nan"):
        for tok in re.findall(r"\d+", cap)[:64]:
            tokens.append(f"cap:{tok}")
    return tokens


def build_hashed_embeddings(token_lists: list[list[str]], seed: int = SEED) -> np.ndarray:
    """Deterministic hashed TF-IDF -> randomized 64-d SVD -> L2-normalized embeddings."""
    import numpy as np

    n = len(token_lists)
    # Compute document frequencies per hash bucket for IDF weighting.
    df = np.zeros(HASH_DIM, dtype=np.float64)
    per_item: list[dict[int, float]] = []
    for toks in token_lists:
        acc: dict[int, float] = {}
        seen: set[int] = set()
        for tok in toks:
            b, s = _hash_bucket(tok)
            acc[b] = acc.get(b, 0.0) + s
            seen.add(b)
        for b in seen:
            df[b] += 1.0
        per_item.append(acc)
    idf = np.log((1.0 + n) / (1.0 + df)) + 1.0

    # Deterministic Gaussian random projection + power iteration SVD in float32.
    rng = np.random.default_rng(seed)
    oversample = EMBED_DIM + 16
    omega = rng.standard_normal((HASH_DIM, oversample), dtype=np.float32)

    def matmul_right(mat: np.ndarray) -> np.ndarray:
        out = np.zeros((n, mat.shape[1]), dtype=np.float32)
        for i, acc in enumerate(per_item):
            if not acc:
                continue
            idx = np.fromiter(acc.keys(), dtype=np.int32)
            vals = np.fromiter(acc.values(), dtype=np.float32)
            # Sublinear signed TF * IDF
            weights = np.sign(vals) * (1.0 + np.log1p(np.abs(vals))) * idf[idx].astype(np.float32)
            norm = float(np.linalg.norm(weights))
            if norm > 0.0:
                weights /= norm
            out[i] = weights @ mat[idx]
        return out

    def matmul_left_t(mat: np.ndarray) -> np.ndarray:
        out = np.zeros((HASH_DIM, mat.shape[1]), dtype=np.float32)
        for i, acc in enumerate(per_item):
            if not acc:
                continue
            idx = np.fromiter(acc.keys(), dtype=np.int32)
            vals = np.fromiter(acc.values(), dtype=np.float32)
            weights = np.sign(vals) * (1.0 + np.log1p(np.abs(vals))) * idf[idx].astype(np.float32)
            norm = float(np.linalg.norm(weights))
            if norm > 0.0:
                weights /= norm
            out[idx] += np.outer(weights, mat[i])
        return out

    # 1 power iteration randomized SVD for clean top-64 semantic directions.
    y = matmul_right(omega)
    q, _ = np.linalg.qr(y, mode="reduced")
    b_t = matmul_left_t(q)  # (HASH_DIM, oversample)
    u_b, s_b, vt_b = np.linalg.svd(b_t.T, full_matrices=False)
    emb = (q @ u_b[:, :EMBED_DIM]) * s_b[:EMBED_DIM]
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    return (emb / norms).astype(np.float32)


def residual_kmeans_numpy(x: np.ndarray, levels: int = LEVELS, codebook: int = CODEBOOK_SIZE,
                          iters: int = KMEANS_ITERS) -> np.ndarray:
    """Deterministic multi-level residual k-means matching the paper's RQ-VAE style."""
    import numpy as np

    n, d = x.shape
    residual = x.astype(np.float32, copy=True)
    codes = np.zeros((n, levels), dtype=np.int32)
    batch = 8192
    for level in range(levels):
        k = min(codebook, n)
        init_idx = np.linspace(0, n - 1, num=k, dtype=np.int64)
        centers = residual[init_idx].copy()
        labels = np.zeros(n, dtype=np.int32)
        for _ in range(iters):
            c_norm = np.sum(centers * centers, axis=1)[None, :]
            for start in range(0, n, batch):
                xb = residual[start:start + batch]
                dists = np.sum(xb * xb, axis=1, keepdims=True) + c_norm - 2.0 * (xb @ centers.T)
                labels[start:start + batch] = np.argmin(dists, axis=1)
            counts = np.bincount(labels, minlength=k).astype(np.float32)
            sums = np.zeros_like(centers)
            np.add.at(sums, labels, residual)
            nonempty = counts > 0
            centers[nonempty] = sums[nonempty] / counts[nonempty, None]
        codes[:, level] = labels
        residual -= centers[labels]
    return codes


def write_gz_map(path: Path, dataset: str, item_ids: list[str], codes: np.ndarray) -> dict:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(("dataset", "item_id", "sid"))
    for iid, code in zip(item_ids, codes):
        toks = [f"c{lvl}:{int(v)}" for lvl, v in enumerate(code)]
        w.writerow((dataset, iid, json.dumps(toks, separators=(",", ":"))))
    raw = buf.getvalue().encode("utf-8")
    gz_buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=gz_buf, compresslevel=9, mtime=0) as gz:
        gz.write(raw)
    gz_bytes = gz_buf.getvalue()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gz_bytes)
    return {
        "dataset": dataset,
        "path": str(path),
        "rows": len(item_ids),
        "unique_codes": len({tuple(c.tolist()) for c in codes}),
        "gzip_bytes": len(gz_bytes),
        "gzip_sha256": hashlib.sha256(gz_bytes).hexdigest(),
    }


def build_qilin(qilin_root: Path, cohort_csv: Path, out_gz: Path) -> dict:
    import pyarrow.parquet as pq

    with cohort_csv.open(newline="", encoding="utf-8") as f:
        cohort = sorted({r["item_id"] for r in csv.DictReader(f)})
    cohort_set = set(cohort)
    feats: dict[str, list[str]] = {}
    notes_dir = qilin_root / "notes"
    cols = ["note_idx", "note_title", "note_content", "note_type", "taxonomy1_id", "taxonomy2_id", "taxonomy3_id"]
    for pq_path in sorted(notes_dir.glob("*.parquet")):
        tbl = pq.read_table(pq_path, columns=cols)
        pycols = {c: tbl[c].to_pylist() for c in cols}
        for i, idx in enumerate(pycols["note_idx"]):
            sid = str(idx)
            if sid in cohort_set:
                feats[sid] = _iter_qilin_tokens(
                    pycols["note_title"][i] or "",
                    pycols["note_content"][i] or "",
                    str(pycols["taxonomy1_id"][i] or ""),
                    str(pycols["taxonomy2_id"][i] or ""),
                    str(pycols["taxonomy3_id"][i] or ""),
                    str(pycols["note_type"][i] if pycols["note_type"][i] is not None else ""),
                )
    if len(feats) != len(cohort):
        raise ValueError(f"Qilin notes matched {len(feats)}/{len(cohort)}")
    emb = build_hashed_embeddings([feats[iid] for iid in cohort])
    codes = residual_kmeans_numpy(emb)
    return write_gz_map(out_gz, "qilin", cohort, codes)


def build_kuaisar(kuaisar_root: Path, ref_map_gz: Path, out_gz: Path) -> dict:
    with gzip.open(ref_map_gz, "rt", encoding="utf-8", newline="") as f:
        cohort = sorted({r["item_id"] for r in csv.DictReader(f)})
    cohort_set = set(cohort)
    feats: dict[str, list[str]] = {}
    with (kuaisar_root / "item_features.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            iid = r["item_id"]
            if iid in cohort_set and iid not in feats:
                feats[iid] = _iter_kuaisar_tokens(r)
    if len(feats) != len(cohort):
        raise ValueError(f"KuaiSAR item_features matched {len(feats)}/{len(cohort)}")
    emb = build_hashed_embeddings([feats[iid] for iid in cohort])
    codes = residual_kmeans_numpy(emb)
    return write_gz_map(out_gz, "kuaisar", cohort, codes)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--qilin-root", type=Path, help="Qilin snapshot with notes/ (NumPy and PyArrow, .[provider]).")
    p.add_argument("--qilin-cohort", type=Path)
    p.add_argument("--out-qilin", type=Path)
    p.add_argument("--kuaisar-root", type=Path, help="KuaiSAR_final directory (NumPy only, .[calibration]).")
    p.add_argument("--kuaisar-ref-map", type=Path)
    p.add_argument("--out-kuaisar", type=Path)
    args = p.parse_args()
    qilin = (args.qilin_root, args.qilin_cohort, args.out_qilin)
    kuaisar = (args.kuaisar_root, args.kuaisar_ref_map, args.out_kuaisar)
    if not any(qilin + kuaisar):
        p.error("Specify the Qilin or KuaiSAR inputs and output path.")
    if any(qilin) and not all(qilin):
        p.error("Qilin requires --qilin-root, --qilin-cohort and --out-qilin.")
    if any(kuaisar) and not all(kuaisar):
        p.error("KuaiSAR requires --kuaisar-root, --kuaisar-ref-map and --out-kuaisar.")
    modules = ("numpy", "pyarrow") if args.qilin_root else ("numpy",)
    missing = [name for name in modules if find_spec(name) is None]
    if missing:
        extra = "provider" if args.qilin_root else "calibration"
        p.error(
            f"Building maps needs {', '.join(missing)}. "
            f"Run python -m pip install -e '.[{extra}]' in the SIDDuet checkout."
        )
    summary = []
    if args.qilin_root:
        summary.append(build_qilin(args.qilin_root, args.qilin_cohort, args.out_qilin))
    if args.kuaisar_root:
        summary.append(build_kuaisar(args.kuaisar_root, args.kuaisar_ref_map, args.out_kuaisar))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
