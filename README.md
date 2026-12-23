# MASHeritage: Bilingual Malaysian Heritage Q&A Assistant

MASHeritage is a retrieval-augmented generation (RAG) assistant that answers questions about Malaysian heritage sites in **English and Malay**, using official public documents. Every answer cites its source document and page or section. It is informational only.

## Problem Statement
Information about heritage sites is scattered across UNESCO files, national heritage pages and museum websites, in two languages and different wording. Visitors and students cannot easily find or compare it.

## Users
- Tourists (local and international)
- History and heritage students
- Tour guides and museum staff

## Why AI
- Cross-lingual retrieval (Malay question, English document) that keyword search cannot do
- Synthesis and comparison across several documents
- Easy updates by re-indexing documents

## Data Sources
See [`data/SOURCES.md`](data/SOURCES.md). Minimum 3 public sources: UNESCO World Heritage Centre, Jabatan Warisan Negara / state heritage bodies, and museum or site operator pages.

## Scope
**In scope:** bilingual Q&A with citations, cross-lingual retrieval, metadata filters, comparison of 2-3 sites, "not found" responses, simple UI.
**Out of scope:** itinerary planning or booking, live info (hours, prices), settling disputed history, image recognition, unrelated chat.

## Architecture
```
Docs (EN/MS) -> Ingestion & cleaning -> Language detection -> Chunking + metadata
   -> Multilingual embeddings -> Vector store
Question -> Language detect -> Query rewrite -> Retrieve (+filters) -> (Rerank)
   -> LLM answer with citations -> Guardrails -> UI
```

## Risks and Controls
See [`docs/risk_analysis.md`](docs/risk_analysis.md).

## Evaluation Plan
80-100 Q&A pairs, 50% English and 50% Malay, including cross-lingual and unanswerable questions. Metrics: Recall@5, MRR, correctness, faithfulness, citation accuracy, abstention rate, language consistency, latency. Baselines: BM25 vs multilingual embeddings vs hybrid.

## Topic 3 Data Engineering Deliverables (Week 3)

In Week 3, the project transitioned from specifications to an executable, reproducible V1 Data Pipeline for **Pathway A (Document / Text)**:

| Deliverable Artefact | Location in Repository | Description & Role |
|---|---|---|
| **Runnable Notebook** | [`notebooks/week3_pipeline.ipynb`](notebooks/week3_pipeline.ipynb) | Google Colab executable pipeline: ingestion, inspection, chunking comparison, validation, and repeatability smoke tests. |
| **Data Inventory** | [`docs/week3_data_inventory.md`](docs/week3_data_inventory.md) | Comprehensive audit of 11 official sources, licenses, character counts, raw/prepared storage separation, and inspection evidence. |
| **Pipeline Diagram** | [`docs/week3_pipeline_diagram.png`](docs/week3_pipeline_diagram.png) | Visual workflow showing Ingest → Inspect → Prepare → Validate → Lineage with 2 annotated failure points and responses ([Source .mmd](docs/week3_pipeline_diagram.mmd)). |
| **Pipeline Decisions** | [`docs/week3_pipeline_decisions.md`](docs/week3_pipeline_decisions.md) | Engineering decisions (ETL vs ELT, batch rationale), chunking comparisons, stage contracts, and trade-offs. |
| **Part B Lineage Manifest** | [`data/week3_manifest.json`](data/week3_manifest.json) | Lineage manifest recording source-to-output SHA-256 transformations and chunk parameters. |
| **Part C Pipeline Artefacts** | [`data/pipeline_v1/documents/`](data/pipeline_v1/documents/) | Executable pipeline outputs (`prepared_text.jsonl` containing 215 chunks with citations, and `pipeline_manifest.json`). |

## Topic 4 Data Quality & Responsible Data Deliverables (Week 4)

In Week 4, the prepared corpus underwent comprehensive quality profiling, Pandera schema validation, exact deduplication, coverage and bias risk tracing, and governance review:

| Deliverable Artefact | Location in Repository | Description & Role |
|---|---|---|
| **Quality Notebook** | [`notebooks/week4_quality.ipynb`](notebooks/week4_quality.ipynb) | End-to-end executable notebook: hand-off verification, chunk profiling, Pandera schema rules, SHA-256 deduplication, and coverage analysis. |
| **Data Quality & Bias Report** | [`docs/week4_data_quality_report.md`](docs/week4_data_quality_report.md) | Formal 8-section audit report with Quality Scorecard, triage findings, bias propagation models, and **GO WITH CONDITIONS** gate decision. |
| **Reviewed Cleaned Corpus (JSONL)** | [`data/prepared_chunks_clean.jsonl`](data/prepared_chunks_clean.jsonl) | Auditable cleaned corpus (189 unique chunks) after removing 26 exact duplicate boilerplate chunks. **Feeds into Topic 7 Vectorstore.** |
| **Reviewed Cleaned Corpus (PKL)** | [`data/chunks_clean.pkl`](data/chunks_clean.pkl) | Notebook-compatible cleaned corpus (189 Document objects) retained for downstream course code. |
| **Validation Failures Log** | [`docs/week4_validation_failures.csv`](docs/week4_validation_failures.csv) | Machine-readable log of Pandera validation rule evaluations and triage decisions. |
| **Duplicate Review Audit** | [`docs/week4_duplicate_review.csv`](docs/week4_duplicate_review.csv) | Audit trail of all 26 detected duplicates, source provenance, and removal actions. |
| **Coverage Visualisation** | [`docs/week4_coverage_by_source.png`](docs/week4_coverage_by_source.png) | High-resolution distribution chart of prepared chunks across all 11 official source documents. |

## Topic 5 Model Selection Deliverables (Week 5)

In Week 5 (Phase 2), we evaluated candidate generation models using the Topic 4 audited corpus (`GO WITH CONDITIONS`, 189 unique chunks) and a controlled 10-item private mini evaluation (5 EN / 5 MS):

- **Decision Status:** **PROVISIONAL** — `qwen3.5:9b` (`6488c96fa5fa`, local Ollama) selected provisionally to advance to Topic 6 prompt/language-locking and guardrail remediation (`llama3.2:3b` retained as fast alternative; `gpt-4o-mini` rejected at pre-eval hard filter H1/H3).
- **Test Status:** Both eligible local open-weight models completed 10/10 runs with 0 execution errors (strict rubric: `qwen3.5:9b` 4/10, 9/10 factual ignoring language drift, 5/5 exact citations, median 5.25 s; `llama3.2:3b` 3/10, 0/5 exact citations, 1 mistranslation, 1 scope violation, median 1.63 s).
- **Unresolved Actions (Topic 6):** Enforce strict per-turn output-language directives to eliminate EN→MS drift and minor CJK script leakage, add ADR-2 pre-LLM out-of-scope guardrail, and re-run `evaluation/week5_private_eval.json` targeting `≥ 8/10` strict pass rate.

| Deliverable Artefact | Location in Repository | Description & Role |
|---|---|---|
| **Primary Report (MSDR)** | [`docs/week5_model_selection_decision_record.md`](docs/week5_model_selection_decision_record.md) | Versioned 10-section Model Selection Decision Record (MSDR-W5-001). |
| **E-Learning PDF Copy** | [`docs/week5_model_selection_decision_record.pdf`](docs/week5_model_selection_decision_record.pdf) | Formatted PDF export of the MSDR for course submission. |
| **Private Mini Evaluation Set** | [`evaluation/week5_private_eval.json`](evaluation/week5_private_eval.json) | 10-item task-specific bilingual evaluation specification with static evidence and predefined rubric. |
| **Evaluation Results (CSV)** | [`evaluation/week5_evaluation_results.csv`](evaluation/week5_evaluation_results.csv) | Actual executed outcomes, token usage, latencies, rubric grades, and failure categories. |
| **Full Raw Outputs (JSON)** | [`evaluation/week5_raw_outputs.json`](evaluation/week5_raw_outputs.json) | Complete verbatim outputs from both local models for audit and Topic 6 comparison. |
| **Reproducible Runner** | [`evaluation/run_week5_eval.py`](evaluation/run_week5_eval.py) | Standalone Python script to reproduce the controlled Ollama evaluation. |
| **Companion Notebook** | [`notebooks/week5_model_selection.ipynb`](notebooks/week5_model_selection.ipynb) | Executed analysis notebook validating hand-off, eval spec, scores, and latency chart. |
| **Comparison Chart** | [`docs/week5_eval_comparison.png`](docs/week5_eval_comparison.png) | Quality, citation compliance, bilingual parity, and per-item latency comparison plot. |

## Topic 6 — AI integration
- **Model / configuration:** `qwen3.5:9b` (`6488c96fa5fa`, local Ollama) + **`V3_decomposed`** (`prompts/v3_decomposed.txt`, Pydantic `HeritageResponse` v1.0.0)
- **Service:** [`src/ai_service.py`](src/ai_service.py) — reusable 5-stage pipeline (`input_check` → `prepare` → `invoke+validate` → `output_check` → `return`) with clean-import verification
- **Report:** [`docs/week6_integration_report.md`](docs/week6_integration_report.md) ([PDF export](docs/week6_integration_report.pdf))
- **Evidence:** [`week6_prompt_context_comparison.csv`](evaluation/week6_prompt_context_comparison.csv) (30 cases) · [`week6_security_tests.csv`](evaluation/week6_security_tests.csv) (6 cases) · [`week6_integration_results.csv`](evaluation/week6_integration_results.csv) (16 cases) · [`integration_bundle_v1.json`](config/integration_bundle_v1.json) · [`week6_ai_integration.ipynb`](notebooks/week6_ai_integration.ipynb)
- **Status / limitations:** Topic 5 EN→MS drift & CJK leakage **eliminated** (`10/10` lang match, `5/5` inline citations + structured `source_refs`, `0/4` security violations, `0/2` false refusals, `0/6` leakage). Minor limitations: `V3_decomposed` local median latency `9.87 s` (exceeds production `NFR1` `< 4.0 s` p90); `E08` returned `INSUFFICIENT_EVIDENCE` instead of `CLARIFY`.
- **Next milestone:** Topic 7 — connect hybrid bilingual retrieval (`BGE-M3` + BM25 over `data/prepared_chunks_clean_v2.jsonl`) into `query_ai_service()` and re-run indirect-injection tests.

## Corpus v2 — Bilingual Balance Remediation (EN/MS)
To fix the Topic 4 Malay data gap (`98.4% EN / 1.6% MS`) and remove confirmed defects without altering Topic 3–6 v1 audit files:
- **Script:** [`src/ingestion/build_corpus_v2.py`](src/ingestion/build_corpus_v2.py)
- **Cleaned Corpus v2:** [`data/prepared_chunks_clean_v2.jsonl`](data/prepared_chunks_clean_v2.jsonl) & [`data/chunks_clean_v2.pkl`](data/chunks_clean_v2.pkl) (**349 unique chunks: 161 EN [46.1%], 188 MS [53.9%]**)
- **Added Official MS Source:** [`data/raw/MOTAC_CULTURE_STATS.pdf`](data/raw/MOTAC_CULTURE_STATS.pdf) (*Buku Data Sektor Kebudayaan 2022–2024*, 66/68 pages extracted → **188 MS chunks** with exact page numbers)
- **Removed v1 Defects (28):** 9 mis-tagged Arabic chunks, 4 mis-tagged Chinese/CJK chunks, 6 JWN navigation/footer boilerplate chunks, 9 short fragments (`< 40` chars)
- **Manifest & Chart:** [`data/corpus_v2_manifest.json`](data/corpus_v2_manifest.json) · [`docs/corpus_v2_coverage.png`](docs/corpus_v2_coverage.png)

## How to Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python src/ingestion/fetch_sources.py   # downloads pages listed in data/sources.csv
python evaluation/run_week5_eval.py     # runs Topic 5 local Ollama evaluation (optional)
pytest                                  # runs smoke tests verifying Week 1-5 deliverables
```

## Roadmap
Weeks 1-2 scoping and data; 3-4 ingestion, pipeline & data quality; 5-6 model selection & prompt design; 7 vectorstore & first RAG; 8-9 hybrid retrieval & reranking; 10 guardrails; 11-12 UI; 13 final evaluation; 14 demo and `v1.0`.

## Disclaimer
MASHeritage reports what its source documents state and may be incomplete or outdated. Verify important details with the official source. It is not an official heritage authority service.
