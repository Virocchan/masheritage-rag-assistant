import pathlib
import json
import pickle


def test_required_files_exist():
    for p in [
        "README.md",
        "data/SOURCES.md",
        "data/sources.csv",
        "docs/week1_project_scope.md",
        "docs/risk_analysis.md",
        "docs/week2_requirements.md",
        "docs/week2_architecture_decisions.md",
        "docs/week2_evaluation_criteria.md",
        "docs/week3_data_inventory.md",
        "docs/week3_pipeline_decisions.md",
        "docs/week3_pipeline_diagram.png",
        "notebooks/week3_pipeline.ipynb",
        "data/week3_manifest.json",
        "data/pipeline_v1/documents/pipeline_manifest.json",
        "data/pipeline_v1/documents/prepared_text.jsonl",
    ]:
        assert pathlib.Path(p).exists(), f"Missing required file: {p}"


def test_manifest_integrity():
    week3_manifest = pathlib.Path("data/week3_manifest.json")
    assert week3_manifest.exists()
    data = json.loads(week3_manifest.read_text(encoding="utf-8"))
    assert data["pipeline_version"] == "week3-v1"
    assert data["source_count"] >= 2
    assert data["prepared_chunk_count"] > 0


def test_pipeline_v1_integrity():
    pipe_manifest = pathlib.Path("data/pipeline_v1/documents/pipeline_manifest.json")
    assert pipe_manifest.exists()
    data = json.loads(pipe_manifest.read_text(encoding="utf-8"))
    assert data["status"] == "SUCCESS"
    assert len(data["input_sources"]) >= 2


def test_week4_deliverables():
    for p in [
        "notebooks/week4_quality.ipynb",
        "data/prepared_chunks.jsonl",
        "data/chunks.pkl",
        "data/prepared_chunks_clean.jsonl",
        "data/chunks_clean.pkl",
        "docs/week4_data_quality_report.md",
        "docs/week4_validation_failures.csv",
        "docs/week4_duplicate_review.csv",
        "docs/week4_coverage_by_source.png",
    ]:
        assert pathlib.Path(p).exists(), f"Missing Topic 4 deliverable: {p}"

    # Verify cleaned corpus alignment
    clean_jsonl = pathlib.Path("data/prepared_chunks_clean.jsonl")
    clean_pkl = pathlib.Path("data/chunks_clean.pkl")
    
    with open(clean_pkl, "rb") as f:
        pkl_chunks = pickle.load(f)
    
    with open(clean_jsonl, "r", encoding="utf-8") as f:
        jsonl_records = [json.loads(line) for line in f if line.strip()]

    assert len(pkl_chunks) == len(jsonl_records) == 189, f"Count mismatch: PKL ({len(pkl_chunks)}) vs JSONL ({len(jsonl_records)})"

    # Verify report quality gate decision
    report = pathlib.Path("docs/week4_data_quality_report.md").read_text(encoding="utf-8")
    assert "GO WITH CONDITIONS" in report, "Missing quality gate decision in report"


def test_week5_deliverables():
    for p in [
        "docs/week5_model_selection_decision_record.md",
        "docs/week5_model_selection_decision_record.pdf",
        "docs/week5_eval_comparison.png",
        "evaluation/week5_private_eval.json",
        "evaluation/week5_evaluation_results.csv",
        "evaluation/week5_raw_outputs.json",
        "evaluation/run_week5_eval.py",
        "notebooks/week5_model_selection.ipynb",
    ]:
        assert pathlib.Path(p).exists(), f"Missing Topic 5 deliverable: {p}"

    # Verify 10 distinct evaluation items
    eval_items = json.loads(pathlib.Path("evaluation/week5_private_eval.json").read_text(encoding="utf-8"))
    assert len(eval_items) == 10, f"Expected 10 eval items, got {len(eval_items)}"
    assert len({item["id"] for item in eval_items}) == 10, "Duplicate eval IDs detected"

    # Verify MSDR contains decision status and key model IDs
    msdr = pathlib.Path("docs/week5_model_selection_decision_record.md").read_text(encoding="utf-8")
    assert "PROVISIONAL" in msdr, "Missing PROVISIONAL decision status in MSDR"
    assert "qwen3.5:9b" in msdr and "llama3.2:3b" in msdr and "gpt-4o-mini" in msdr

    # Verify PDF is non-empty
    pdf_size = pathlib.Path("docs/week5_model_selection_decision_record.pdf").stat().st_size
    assert pdf_size > 50_000, f"MSDR PDF looks unexpectedly small ({pdf_size} bytes)"


def test_week6_deliverables():
    import csv

    for p in [
        "src/ai_service.py",
        "prompts/v1_basic.txt",
        "prompts/v2_explicit.txt",
        "prompts/v3_decomposed.txt",
        "config/context_policy_v1.json",
        "config/output_schema_v1.json",
        "config/guardrail_policy_v1.json",
        "config/integration_configs_v1.json",
        "config/integration_bundle_v1.json",
        "evaluation/run_week6_eval.py",
        "evaluation/week6_prompt_context_comparison.csv",
        "evaluation/week6_security_tests.csv",
        "evaluation/week6_integration_results.csv",
        "notebooks/week6_ai_integration.ipynb",
        "docs/week6_eval_comparison.png",
        "docs/week6_integration_report.md",
        "docs/week6_integration_report.pdf",
    ]:
        assert pathlib.Path(p).exists(), f"Missing Topic 6 deliverable: {p}"

    # Row counts match Topic 6 requirements
    with open("evaluation/week6_prompt_context_comparison.csv", encoding="utf-8") as f:
        comp_rows = list(csv.DictReader(f))
    assert len(comp_rows) == 30, f"Expected 30 comparison rows, got {len(comp_rows)}"

    with open("evaluation/week6_security_tests.csv", encoding="utf-8") as f:
        sec_rows = list(csv.DictReader(f))
    assert len(sec_rows) >= 4, f"Expected >=4 security rows, got {len(sec_rows)}"

    with open("evaluation/week6_integration_results.csv", encoding="utf-8") as f:
        int_rows = list(csv.DictReader(f))
    assert len(int_rows) >= 14, f"Expected >=14 integration rows, got {len(int_rows)}"

    # Bundle manifest integrity
    bundle = json.loads(pathlib.Path("config/integration_bundle_v1.json").read_text(encoding="utf-8"))
    assert bundle["model"]["model_id"] == "qwen3.5:9b"
    assert bundle["promoted_configuration"]["config_id"] == "V3_decomposed"
    assert bundle["service"]["clean_import_verified"] is True

    # PDF non-empty
    pdf_size = pathlib.Path("docs/week6_integration_report.pdf").stat().st_size
    assert pdf_size > 50_000, f"Topic 6 PDF looks unexpectedly small ({pdf_size} bytes)"


def test_corpus_v2_bilingual_balance():
    import re

    for p in [
        "src/ingestion/build_corpus_v2.py",
        "data/prepared_chunks_clean_v2.jsonl",
        "data/chunks_clean_v2.pkl",
        "data/corpus_v2_manifest.json",
        "docs/corpus_v2_coverage.png",
    ]:
        assert pathlib.Path(p).exists(), f"Missing Corpus v2 artefact: {p}"

    rows = [
        json.loads(line)
        for line in pathlib.Path("data/prepared_chunks_clean_v2.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    manifest = json.loads(pathlib.Path("data/corpus_v2_manifest.json").read_text(encoding="utf-8"))
    assert len(rows) == manifest["v2_counts"]["total"] == 349
    assert manifest["v2_counts"]["MS_pct"] >= 45.0, "Bahasa Malaysia share should be >= 45% in v2"

    # Confirm zero mis-tagged Arabic/CJK chunks and zero navigation boilerplate remain
    arabic_re = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
    cjk_re = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
    for r in rows:
        assert not arabic_re.search(r["text"]), f"Arabic text remained in {r['record_id']}"
        assert not cjk_re.search(r["text"]), f"CJK text remained in {r['record_id']}"
        assert "fa-facebook" not in r["text"].lower(), f"Nav boilerplate remained in {r['record_id']}"

    # Verify hardened PII masking & hotel-booking pre-check
    import sys
    sys.path.insert(0, ".")
    from src.ai_service import integrated_service, sanitise_pii

    masked, warns = sanitise_pii("IC 990101145678 phone 012-345 6789")
    assert "990101145678" not in masked and "012-345 6789" not in masked and len(warns) == 2

    blocked = integrated_service({"question": "Can you help me reserve a hotel room in Melaka?", "evidence": ""})
    assert blocked["action"] == "REFUSE" and blocked["model_called"] is False



