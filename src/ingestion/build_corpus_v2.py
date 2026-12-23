"""
Build Versioned Bilingual Corpus v2 — MASHeritage
Remediates Topic 4 Language Imbalance (98.4% EN / 1.6% MS) and confirmed v1 defects:
  1. Removes mis-tagged Arabic chunks (Unicode U+0600-U+06FF) labeled as EN.
  2. Removes navigation/footer-only JWN boilerplate chunks (HRMIS, fa-facebook, etc.).
  3. Extracts, cleans, and chunks the official local Bahasa Malaysia PDF:
     data/raw/MOTAC_CULTURE_STATS.pdf (Buku Data Sektor Kebudayaan 2022-2024, 68 pages).
  4. Preserves Topic 3/4/5/6 v1 corpus files UNTOUCHED for full audit continuity.

Outputs:
  - data/prepared_chunks_clean_v2.jsonl
  - data/chunks_clean_v2.pkl
  - data/corpus_v2_manifest.json
  - docs/corpus_v2_coverage.png
"""

from __future__ import annotations

import hashlib
import json
import pickle
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = REPO_ROOT / "data"
DOCS_DIR = REPO_ROOT / "docs"

V1_JSONL = DATA_DIR / "prepared_chunks_clean.jsonl"
MOTAC_PDF = DATA_DIR / "raw" / "MOTAC_CULTURE_STATS.pdf"
MOTAC_URL = "https://www.motac.gov.my/wp-content/uploads/2026/04/Buku-Data-Sektor-Kebudayaan-2022-2024.pdf"

V2_JSONL = DATA_DIR / "prepared_chunks_clean_v2.jsonl"
V2_PKL = DATA_DIR / "chunks_clean_v2.pkl"
V2_MANIFEST = DATA_DIR / "corpus_v2_manifest.json"
V2_CHART = DOCS_DIR / "corpus_v2_coverage.png"

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
NAV_BOILERPLATE_RE = re.compile(
    r"(fa-facebook|fa-twitter|fa-youtube-play|HRMIS|Staff Directory|Direktori Staf)",
    re.IGNORECASE,
)


def sha256_text(text: str) -> str:
    norm = re.sub(r"\s+", " ", text.strip())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_pdf_page_text(raw: str) -> str:
    text = raw.replace("\x00", " ").replace("\ufffd", " ")
    # Join broken spaces within lines and normalize multiple newlines
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    # Drop standalone page number lines
    lines = [ln for ln in lines if ln and not re.fullmatch(r"\d{1,3}", ln)]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Paragraph-aware chunking with fallback sliding window matching Topic 3 contract."""
    if len(text) <= size:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # Prefer breaking cleanly at newline or sentence/space boundary
            bp = text.rfind("\n", start + size // 2, end)
            if bp == -1:
                bp = text.rfind(". ", start + size // 2, end)
                if bp != -1:
                    bp += 1
            if bp == -1:
                bp = text.rfind(" ", start + size // 2, end)
            if bp > start:
                end = bp
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def main() -> None:
    v1_rows = [json.loads(ln) for ln in V1_JSONL.read_text(encoding="utf-8").splitlines() if ln.strip()]
    print(f"Loaded v1 cleaned corpus: {len(v1_rows)} chunks")

    v1_lang_counts = {"EN": 0, "MS": 0}
    for r in v1_rows:
        lg = r["metadata"].get("language", "EN")
        v1_lang_counts[lg] = v1_lang_counts.get(lg, 0) + 1

    kept_v1: list[dict[str, Any]] = []
    removed: list[dict[str, str]] = []
    seen_hashes: set[str] = set()

    # Step 1: Filter defects from v1
    for r in v1_rows:
        txt = r["text"].strip()
        rid = r.get("record_id") or r["metadata"].get("record_id", "unknown")
        if ARABIC_RE.search(txt):
            removed.append({"record_id": rid, "reason": "mis_tagged_arabic_in_en_corpus"})
            continue
        if CJK_RE.search(txt):
            removed.append({"record_id": rid, "reason": "mis_tagged_cjk_in_en_corpus"})
            continue
        if NAV_BOILERPLATE_RE.search(txt):
            removed.append({"record_id": rid, "reason": "navigation_footer_boilerplate"})
            continue
        if len(txt) < 40:
            removed.append({"record_id": rid, "reason": f"short_fragment_{len(txt)}_chars"})
            continue
        h = sha256_text(txt)
        if h in seen_hashes:
            removed.append({"record_id": rid, "reason": "exact_duplicate"})
            continue
        seen_hashes.add(h)
        kept_v1.append(r)

    print(f"Retained clean v1 chunks: {len(kept_v1)} | Removed defects/boilerplate: {len(removed)}")

    # Step 2: Extract & chunk MOTAC_CULTURE_STATS.pdf (Bahasa Malaysia)
    assert MOTAC_PDF.exists(), f"Missing MOTAC PDF: {MOTAC_PDF}"
    reader = PdfReader(str(MOTAC_PDF))
    motac_chunks: list[dict[str, Any]] = []
    motac_idx = 0
    motac_pages_used = 0
    motac_dups_skipped = 0

    for page_num, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        cleaned = clean_pdf_page_text(raw)
        if len(cleaned) < 60:
            continue
        motac_pages_used += 1
        for piece in chunk_text(cleaned, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
            if len(piece) < 40:
                continue
            h = sha256_text(piece)
            if h in seen_hashes:
                motac_dups_skipped += 1
                continue
            seen_hashes.add(h)
            motac_idx += 1
            rec_id = f"MOTAC_CULTURE_STATS-{motac_idx:04d}"
            motac_chunks.append({
                "chunk_id": len(kept_v1) + motac_idx - 1,
                "text": piece,
                "metadata": {
                    "source": "data/raw/MOTAC_CULTURE_STATS.pdf",
                    "source_id": "MOTAC_CULTURE_STATS",
                    "source_url": MOTAC_URL,
                    "publisher": "Kementerian Pelancongan, Seni dan Budaya (MOTAC)",
                    "language": "MS",
                    "site": "Malaysia (Cultural Sector 2022-2024)",
                    "chunk_index": motac_idx,
                    "record_id": rec_id,
                    "page": page_num,
                },
                "record_id": rec_id,
                "char_count": len(piece),
            })

    # Re-index chunk_id sequentially across v2 corpus
    v2_rows = kept_v1 + motac_chunks
    for idx, r in enumerate(v2_rows):
        r["chunk_id"] = idx

    v2_lang_counts: dict[str, int] = {}
    v2_src_counts: dict[str, int] = {}
    for r in v2_rows:
        lg = r["metadata"]["language"]
        sid = r["metadata"]["source_id"]
        v2_lang_counts[lg] = v2_lang_counts.get(lg, 0) + 1
        v2_src_counts[sid] = v2_src_counts.get(sid, 0) + 1

    # Save v2 JSONL & PKL
    with V2_JSONL.open("w", encoding="utf-8") as f:
        for r in v2_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    with V2_PKL.open("wb") as f:
        pickle.dump(v2_rows, f)

    # Compute exact percentages
    v1_total = len(v1_rows)
    v2_total = len(v2_rows)
    v1_ms_pct = round(100 * v1_lang_counts.get("MS", 0) / v1_total, 1)
    v1_en_pct = round(100 * v1_lang_counts.get("EN", 0) / v1_total, 1)
    v2_ms_pct = round(100 * v2_lang_counts.get("MS", 0) / v2_total, 1)
    v2_en_pct = round(100 * v2_lang_counts.get("EN", 0) / v2_total, 1)

    manifest = {
        "corpus_version": "v2.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": "MASHeritage",
        "purpose": "Remediate Topic 4 Bahasa Malaysia language imbalance and remove confirmed v1 defects (mis-tagged Arabic chunks, JWN navigation boilerplate, short fragments).",
        "source_v1_corpus": "data/prepared_chunks_clean.jsonl",
        "source_v1_sha256": sha256_file(V1_JSONL),
        "motac_pdf_source": "data/raw/MOTAC_CULTURE_STATS.pdf",
        "motac_pdf_url": MOTAC_URL,
        "motac_pdf_sha256": sha256_file(MOTAC_PDF),
        "motac_pages_total": len(reader.pages),
        "motac_pages_used": motac_pages_used,
        "motac_chunks_added": len(motac_chunks),
        "motac_duplicates_skipped": motac_dups_skipped,
        "v1_counts": {"total": v1_total, **v1_lang_counts, "EN_pct": v1_en_pct, "MS_pct": v1_ms_pct},
        "v2_counts": {"total": v2_total, **v2_lang_counts, "EN_pct": v2_en_pct, "MS_pct": v2_ms_pct},
        "v2_by_source": v2_src_counts,
        "removed_v1_defects_count": len(removed),
        "removed_v1_defects": removed,
        "output_jsonl": "data/prepared_chunks_clean_v2.jsonl",
        "output_jsonl_sha256": sha256_file(V2_JSONL),
        "output_pkl": "data/chunks_clean_v2.pkl",
        "chunk_params": {"chunk_size_chars": CHUNK_SIZE, "chunk_overlap_chars": CHUNK_OVERLAP},
    }
    V2_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"V1: total={v1_total} (EN={v1_lang_counts.get('EN',0)} [{v1_en_pct}%], MS={v1_lang_counts.get('MS',0)} [{v1_ms_pct}%])")
    print(f"V2: total={v2_total} (EN={v2_lang_counts.get('EN',0)} [{v2_en_pct}%], MS={v2_lang_counts.get('MS',0)} [{v2_ms_pct}%])")
    print(f"Saved: {V2_JSONL}, {V2_PKL}, {V2_MANIFEST}")

    # Generate crisp comparison chart
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), dpi=160)
    fig.patch.set_facecolor("white")

    # Panel 1: Language Share Before (v1) vs After (v2)
    cats = ["Corpus v1\n(n=189)", f"Corpus v2\n(n={v2_total})"]
    en_vals = [v1_lang_counts.get("EN", 0), v2_lang_counts.get("EN", 0)]
    ms_vals = [v1_lang_counts.get("MS", 0), v2_lang_counts.get("MS", 0)]
    x = np.arange(len(cats))
    w = 0.34
    b1 = axes[0].bar(x - w / 2, en_vals, w, label="English (EN)", color="#1d4ed8")
    b2 = axes[0].bar(x + w / 2, ms_vals, w, label="Bahasa Malaysia (MS)", color="#0f766e")
    axes[0].set_ylim(0, max(en_vals + ms_vals) * 1.25)
    axes[0].set_ylabel("Number of Clean Chunks")
    axes[0].set_title("Bilingual Balance: Corpus v1 vs v2", fontsize=11, fontweight="bold")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cats, fontsize=9)
    axes[0].legend(fontsize=8)
    axes[0].grid(axis="y", alpha=0.25)
    for bar, pct in zip(b1, [v1_en_pct, v2_en_pct]):
        h = bar.get_height()
        axes[0].text(bar.get_x() + bar.get_width() / 2, h + 4, f"{int(h)}\n({pct}%)", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    for bar, pct in zip(b2, [v1_ms_pct, v2_ms_pct]):
        h = bar.get_height()
        axes[0].text(bar.get_x() + bar.get_width() / 2, h + 4, f"{int(h)}\n({pct}%)", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    # Panel 2: Chunks by Source in Corpus v2
    sorted_srcs = sorted(v2_src_counts.items(), key=lambda kv: kv[1], reverse=True)
    src_labels = [k for k, _ in sorted_srcs]
    src_vals = [v for _, v in sorted_srcs]
    src_colors = ["#0f766e" if k == "MOTAC_CULTURE_STATS" else "#1d4ed8" for k in src_labels]
    y = np.arange(len(src_labels))
    axes[1].barh(y, src_vals, color=src_colors)
    axes[1].set_yticks(y)
    axes[1].set_yticklabels(src_labels, fontsize=7.5)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Clean Chunks")
    axes[1].set_title("Corpus v2 Coverage by Official Source", fontsize=11, fontweight="bold")
    axes[1].grid(axis="x", alpha=0.25)
    for i, v in enumerate(src_vals):
        axes[1].text(v + 2, i, str(v), va="center", fontsize=7.5, fontweight="bold")

    plt.tight_layout()
    plt.savefig(V2_CHART, dpi=160, bbox_inches="tight")
    print(f"Saved chart: {V2_CHART}")


if __name__ == "__main__":
    main()
