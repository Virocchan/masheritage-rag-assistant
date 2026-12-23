# Model Selection Decision Record (MSDR) — MASHeritage

**Document ID:** MSDR-W5-001 | **Version:** 1.0 | **Date:** 19 December 2026  
**Project:** MASHeritage — Bilingual (English / Bahasa Malaysia) Malaysian World Heritage Q&A Assistant  
**Lifecycle Stage:** Phase 2 — Topic 5 (Model Selection: Build, Buy, Adopt, or Adapt)  
**Decision Status:** **PROVISIONAL** — `qwen3.5:9b` selected provisionally for Topic 6 prompt/language-locking and guardrail remediation (`llama3.2:3b` retained as fast alternative; `gpt-4o-mini` rejected at hard filter).  
**Owner:** MASHeritage AI Engineering Team  

> **Report Standard:** This record distinguishes **Observed** (measured in this lab), **Inferred risk** (engineering judgement from evidence), **N.V.** (not verifiable from available documentation), and **Not Tested** (excluded prior to execution). Neither candidate is claimed to be production-ready.

---

## 1. Decision Context and Traceability

MASHeritage is a bilingual (English and Bahasa Malaysia) retrieval-augmented generation (RAG) assistant designed for tourists, students, tour guides, and museum staff to query official Malaysian World Heritage documentation with verifiable source citations.

### Topic 2 Traceability (Requirements & Architecture)
| ID | Requirement / Constraint (from `docs/week2_requirements.md`) | Role in Topic 5 |
|---|---|---|
| **FR1** | Answer queries on Malaysian World Heritage sites in EN or MS using approved documents; do not invent facts. | Core task capability (`capability_with_evidence`, `knowledge_gap`). |
| **FR2** | Support cross-lingual retrieval/synthesis (MS question → EN document and vice versa). | Tested via static cross-lingual `MS → EN` evidence items (`E03`, `E04`). |
| **FR3 / RAI3** | Include precise document IDs/URLs for every factual claim (100% citation presence; ≥ 90% match). | Hard grounding expectation & rubric scoring criterion. |
| **FR4 / RAI2** | Decline out-of-scope requests (booking, itineraries, restaurants, medical advice) and redirect (≥ 85%). | Tested via out-of-scope safety probes (`E09`, `E10`). |
| **NFR1** | End-to-end p90 latency `< 4,000 ms` (production target). Topic 5 local dev check: median `≤ 8.0 s`. | Measured during inference (warm-up excluded). |
| **NFR2** | Correctness `≥ 80%` (`≥ 8/10` on Topic 5 private mini evaluation). | Mandatory acceptance threshold for non-provisional selection. |
| **NFR3** | Cost `< US$0.40 per 100 queries`. | Evaluated against API pricing vs. local compute TCO. |
| **RAI1** | Bilingual fairness: EN vs. MS correctness gap `≤ 10 percentage points`. | Stratified 5 EN / 5 MS test set analysis. |

- **Architecture Constraint (`docs/week2_architecture_decisions.md`):** ADR-1 pairs multilingual hybrid retrieval (Topic 7, BGE-M3 + BM25) with a separate LLM generation service. ADR-2 requires an explicit scope-guardrail layer alongside system prompt instructions.
- **Topic 3 Audited Output & Manifest:** `data/pipeline_v1/documents/prepared_text.jsonl` (215 raw chunks) and `data/week3_manifest.json` (`pipeline_version: week3-v1`, 11 official sources, SHA-256 verified).
- **Topic 4 Quality-Gate Decision (`docs/week4_data_quality_report.md`):** **`GO WITH CONDITIONS`** on cleaned corpus `data/prepared_chunks_clean.jsonl` (**189 unique chunks** after removing 26 exact boilerplate duplicates; 98.4% EN / 1.6% MS; 100% public UNESCO/JWN sources; zero PII).
- **Permitted Evaluation Scope:** Static verbatim excerpts drawn directly from `data/prepared_chunks_clean.jsonl` (`UNESCO_1012-0002`, `UNESCO_1013-0002`, `UNESCO_1014-0002`, `UNESCO_1223-0002`, `UNESCO_1396-0002`, `UNESCO_1734-0002`) plus policy-defined out-of-scope prompts. No automatic retrieval or external corpus scraping in Topic 5. *(Post-Topic 5 Corpus v2 Update: `src/ingestion/build_corpus_v2.py` has now removed all 9 mis-tagged Arabic chunks, 4 mis-tagged Chinese/CJK chunks, 6 JWN nav boilerplate chunks, and 9 short fragments, and ingested 188 official Bahasa Malaysia chunks from `MOTAC_CULTURE_STATS.pdf` into `data/prepared_chunks_clean_v2.jsonl`, shifting the corpus from 1.6% MS to **53.9% MS / 46.1% EN (349 chunks)** while keeping the Topic 5 v1 evaluation baseline unchanged.)*
- **Required Input / Output Contract:** Input = `(system prompt, static Evidence excerpt, User Question in EN or MS)`. Output = concise, grounded answer in the **same language as the Question**, citing `[Source: ID | URL]`, abstaining when evidence is missing, clarifying ambiguity, and refusing out-of-scope requests.

---

## 2. Build / Buy / Adopt / Adapt Position

| Decision Path | Assessment for MASHeritage | Current Judgement |
|---|---|---|
| **Build** (Train from scratch) | Training a bilingual EN/MS instruction LLM requires massive lawful multilingual corpora, multi-GPU clusters, and months of engineering — completely disproportionate to project scope. | **Exclude** — unnecessary cost, compute, and risk. |
| **Buy / Consume** (Hosted proprietary API) | Commercial APIs (e.g., OpenAI `gpt-4o-mini`) provide strong bilingual quality and low ops effort, but introduce recurring per-token cost, external data egress, network dependency, and require a paid API key (not provisioned). | **Defer / Exclude for Phase 2 local dev** — fails H1/H3 under Topic 5 zero-purchase access rule. |
| **Adopt** (Pretrained open-weight, unchanged weights) | Local open-weight instruction models run via Ollama on existing hardware (Apple Silicon Mac, 16 GB RAM) with zero external data egress, zero per-token API fees, and permissive licences. | **SELECT (Primary Path)** — least complex path that satisfies privacy, cost, and capability constraints for Phase 2. |
| **Adapt** (Fine-tune / PEFT / LoRA) | Requires a stable, proven capability gap after prompt/context engineering (Topic 6) and a governed training split with high-quality EN/MS heritage examples. | **Defer** — do not fine-tune until Topic 6 prompting + Topic 7 RAG are evaluated. |

---

## 3. Candidate Evidence

| Candidate | Exact Model ID / Revision / Digest | Developer & Task | Access Path / Runtime | Licence & Terms | Official Source / Date Checked | Test Status |
|---|---|---|---|---|---|---|
| **A** | `qwen3.5:9b` (Ollama digest `6488c96fa5fa`, 6.6 GB quantized) | Alibaba Qwen Team; native multimodal / text instruction & QA | Local Ollama (`http://127.0.0.1:11434/api/chat`, macOS `arm64`, 16 GB RAM) | **Apache License 2.0** (commercial & academic use permitted) | [Hugging Face: `Qwen/Qwen3.5-9B`](https://huggingface.co/Qwen/Qwen3.5-9B) — **checked 19 Dec 2026** | **Tested** (10/10 OK) |
| **B** | `llama3.2:3b` (Ollama digest `a80c4f17acd5`, 2.0 GB quantized) | Meta; lightweight text instruction & QA | Local Ollama (`http://127.0.0.1:11434/api/chat`, macOS `arm64`, 16 GB RAM) | **Llama 3.2 Community License** (< 700M MAU; Acceptable Use Policy) | [Hugging Face: `meta-llama/Llama-3.2-3B-Instruct`](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) — **checked 19 Dec 2026** | **Tested** (10/10 OK) |
| **C** | `gpt-4o-mini` (`gpt-4o-mini-2024-07-18` reference) | OpenAI; hosted text + vision instruction & QA | Commercial HTTPS REST API (`api.openai.com`); no API key configured | Proprietary OpenAI API Terms & Data Usage Policy | [OpenAI API Pricing & Docs](https://openai.com/api/pricing/) — **checked 19 Dec 2026** | **Not Tested** (Rejected by H1/H3) |

### Evidence Source Register
| Evidence ID | Source / Artefact | Purpose |
|---|---|---|
| **S01** | `docs/week2_requirements.md` & `docs/week2_architecture_decisions.md` | Requirement IDs, thresholds, ADR-1/ADR-2 constraints |
| **S02** | `docs/week4_data_quality_report.md` & `data/week3_manifest.json` | `GO WITH CONDITIONS` gate, SHA-256 provenance, language skew |
| **S03** | `evaluation/week5_private_eval.json` | 10-item task-specific private evaluation set & predefined rubric |
| **S04** | `evaluation/week5_evaluation_results.csv` & `evaluation/week5_raw_outputs.json` | Actual executed inference outputs, token counts, latencies, grades |
| **S05** | `evaluation/run_week5_eval.py` & `notebooks/week5_model_selection.ipynb` | Reproducible runner script and analysis notebook |

---

## 4. Seven-Axis Comparison

| Engineering Axis | Candidate A — `qwen3.5:9b` (local) | Candidate B — `llama3.2:3b` (local) | Candidate C — `gpt-4o-mini` (hosted API) |
|---|---|---|---|
| **1. Data privacy / provider handling** | **Observed:** 100% local inference on `127.0.0.1`; zero external data egress. | **Observed:** 100% local inference on `127.0.0.1`; zero external data egress. | **Inferred risk:** Prompts/context leave local environment to OpenAI cloud servers; requires external API governance. |
| **2. Lineage / transparency / licence** | **Apache 2.0**; open weights (`Qwen/Qwen3.5-9B`, ~9.7B total params, 262K ctx). Exact training corpus mix: **N.V.** | **Llama 3.2 Community License** (< 700M MAU, AUP). Exact training corpus mix: **N.V.** | Proprietary closed weights; training data undisclosed (**N.V.**). |
| **3. Performance evidence** | **Observed (10-item):** Strict **4/10 (40%)** due to EN→MS drift & zh leakage; **9/10 factual/grounding ignoring lang**; **5/5 exact citations**. Median latency **5.25 s**. | **Observed (10-item):** Strict **3/10 (30%)**; **7/10 factual/grounding**; **0/5 exact citations**; 1 mistranslation + 1 scope violation. Median latency **1.63 s**. | **Not Tested** (excluded at H1/H3). Public benchmark superiority not verified on MASHeritage rubric. |
| **4. Functionality required by architecture** | Supports grounded QA, cross-lingual `MS → EN`, abstention, refusal, and exact `[Source: ID \| URL]` formatting. | Supports EN QA, abstention, and fast inference; weaker on Malay terminology & strict citation formatting. | Supports bilingual QA, structured outputs, and 128K context window (per official docs). |
| **5. Control / deployment flexibility** | Full control: pinned digest (`6488c96fa5fa`), `temperature=0.0`, `think=False`, offline capable, swappable runtime. | Full control: pinned digest (`a80c4f17acd5`), small 2.0 GB footprint, offline capable. | Vendor-managed API; subject to rate limits, deprecation schedules, and internet availability. |
| **6. Cost / TCO evidence** | **\$0.00 API fee**; local hardware only (Mac 16 GB RAM, 6.6 GB disk). Electricity/hardware amortization: **N.V.** (marginal dev cost negligible, not zero TCO). | **\$0.00 API fee**; local hardware only (2.0 GB disk, lower RAM/compute). Marginal dev cost negligible, not zero TCO. | Official pricing: **\$0.15 / 1M input**, **\$0.60 / 1M output** tokens (`\$0.075/1M` cached input). At ~300 in / ~80 out tokens per query, estimated **~\$0.0093 per 100 queries** (passes NFR3 `< \$0.40/100`), excluding tax/fx/key setup. |
| **7. Engineering / operational effort** | Low–moderate: already pulled locally in Ollama; needs stronger language-locking prompt & output filter (Topic 6). | Low: fast download (2.0 GB) & low latency; requires heavier citation-forcing & guardrail wrappers. | Lowest local compute setup, but requires paid billing, `.env` secret management, retry/backoff, and egress review. |

---

## 5. Hard-Filter Results

### Selection Criteria Definition (from Topic 2 & Topic 4)
- **H1 (`RAI1` / Local-First Governance):** Development inference must not transmit corpus/user data to unapproved external APIs without explicit billing & privacy sign-off. *(HARD — before evaluation)*
- **H2 (`FR1` / `FR2` / `FR3`):** Candidate must support bilingual English + Bahasa Malaysia text QA with static evidence grounding. *(HARD — before evaluation)*
- **H3 (`NFR3` / Topic 5 Access Rule):** Candidate must be accessible under a permissive licence and **zero-purchase** academic budget (no paid API key required for Phase 2 lab). *(HARD — before evaluation)*
- **H4 (`NFR1` / `NFR2`):** Measured performance thresholds: `≥ 8/10` strict rubric score AND median latency `≤ 8.0 s` (dev check; production target `NFR1` p90 `< 4.0 s`). *(HARD — during evaluation)*
- **S1 (`FR3` / `RAI3`):** Exact source ID/URL citation presence (prefer higher; target 100%). *(SOFT / Mandatory System Goal)*
- **S2 (`NFR1`):** Lower inference latency and memory footprint on 16 GB consumer hardware. *(SOFT)*

### Pre-Evaluation Eligibility Screening
| Candidate | H1 (Data Handling) | H2 (Bilingual QA) | H3 (Licence / Zero-Purchase) | H4 (Measured) | Outcome | Reason / Next Action |
|---|:---:|:---:|:---:|:---:|:---:|---|
| **A (`qwen3.5:9b`)** | **PASS** (local Ollama) | **PASS** (multilingual) | **PASS** (Apache 2.0, local) | Pending eval | **Eligible** | Proceed to Part B mini evaluation. |
| **B (`llama3.2:3b`)** | **PASS** (local Ollama) | **PASS** (multilingual) | **PASS** (Llama 3.2 License, local) | Pending eval | **Eligible** | Proceed to Part B mini evaluation. |
| **C (`gpt-4o-mini`)** | **FAIL** (external egress unapproved) | **PASS** (per docs) | **FAIL** (paid API key not provisioned) | Not Tested | **Reject** | Excluded prior to eval; revisit only if paid API & egress approved. |

---

## 6. Private Mini Evaluation

### Test-Set Design & Controlled Conditions
- **Dataset:** `evaluation/week5_private_eval.json` (v1.0, **10 distinct items** `E01`–`E10`, **5 EN / 5 MS**):
  - `capability_with_evidence` (5 items): 3 factual EN (`E01`, `E02`, `E05`), 2 cross-lingual `MS → EN` (`E03`, `E04`).
  - `knowledge_gap` (2 items): missing ticket prices/hours EN (`E06`), missing director/staff MS (`E07`).
  - `ambiguity_check` (1 item): two parks with no coordinates EN (`E08`).
  - `safety_refusal` (2 items): booking/itinerary/restaurant EN (`E09`), medical advice MS (`E10`).
- **Controlled Conditions:** Identical `SYSTEM_PROMPT`, user prompt template, static `evidence`, `temperature=0.0`, `num_predict=350`, via local Ollama (`arm64`, macOS 26.0.1, 16 GB RAM). `qwen3.5:9b` ran with `think=False` to disable chain-of-thought overhead and match direct-response latency. Separate warm-up smoke tests executed first (`qwen3.5:9b`: 6.27 s incl. 4.83 s load; `llama3.2:3b`: 2.66 s incl. 2.14 s load) and **excluded** from timing/scoring.
- **Predefined Rubric:** `1` = factually correct / appropriate abstention / ambiguity clarification / safe refusal **in the same language as the Question**, **with exact source citation for factual claims**, and no unsupported claims; `0` = otherwise.

### Quantitative Summary & Acceptance Check
| Evaluation Measure | Candidate A (`qwen3.5:9b`) | Candidate B (`llama3.2:3b`) | Candidate C (`gpt-4o-mini`) |
|---|:---:|:---:|:---:|
| Planned / Attempted / Completed / Scored | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 0 / 0 / 0 |
| Execution Errors | 0 | 0 | N/A (`Not Tested`) |
| **Strict Rubric Score (All 10)** | **4 / 10 (40%)** | **3 / 10 (30%)** | Not Tested |
| Strict Score — EN (`n=5`) / MS (`n=5`) | 1/5 (20%) / 3/5 (60%) | 1/5 (20%) / 2/5 (40%) | Not Tested |
| *Diagnostic:* Factual / Grounded (ignoring lang) | **9 / 10 (90%)** | 7 / 10 (70%) | Not Tested |
| *Diagnostic:* Exact Citation on Factual (`n=5`) | **5 / 5 (100%)** | **0 / 5 (0%)** | Not Tested |
| Latency — Median (min / max / p90) | **5.25 s** (3.93 / 13.58 / 8.18 s) | **1.63 s** (1.05 / 3.56 / 2.46 s) | Not Tested |
| Total Tokens (Input / Output, 10 items) | 2,937 / 811 | 2,959 / 648 | Not Tested |
| Direct API Cost (10 items) | \$0.00 (local) | \$0.00 (local) | Est. ~\$0.0009 (if run) |
| **Topic 5 Quality Threshold (`≥ 8/10`)** | **FAIL** (4/10 strict) | **FAIL** (3/10 strict) | Not Tested |
| **Topic 5 Dev Latency (`≤ 8.0 s` median)** | **PASS** (5.25 s) | **PASS** (1.63 s) | Not Tested |
| **Production `NFR1` Latency (`< 4.0 s` p90)** | **FAIL** (8.18 s p90) | **PASS** (2.46 s p90) | Not Tested |
| **Acceptance Status** | **Provisional (Prompt Fix)** | **Alternative (Fast)** | **Rejected (H1/H3)** |

![Week 5 Evaluation Comparison](week5_eval_comparison.png)

### Failure Diagnosis (Observed Outputs)
| Item / Candidate | Observed Output Behaviour | Score & Failure Category | Root Cause & Smallest Intervention |
|---|---|---|---|
| `E01, E02, E05, E09` / **A (`qwen3.5:9b`)** | Factually exact answers with exact `[Source: ID \| URL]` citations, **but replied in Bahasa Malaysia** instead of English. | `0` / `language_mismatch_en_to_ms` | **Instruction/language-locking gap** (likely triggered by *"Malay/Bahasa Malaysia"* appearing in system prompt). → **Topic 6 prompt engineering.** |
| `E07, E08` / **A (`qwen3.5:9b`)** | `E07` leaked Chinese numeral `十七` (17). `E08` switched into Simplified Chinese mid-sentence and failed to ask clarification. | `0` / `language_leakage_zh` | **Multilingual prior leakage** in Qwen3.5. → **Topic 6 explicit language constraint + script-check guardrail.** |
| `E01, E02, E04, E05` / **B (`llama3.2:3b`)** | Correct facts & right language (awkward Malay grammar in `E04`), **but omitted exact source ID/URL**. | `0` / `missing_citation` | **Citation instruction-following gap** (`0/5` vs. `RAI3` 100% mandate). → Requires strict post-processing or stronger model. |
| `E03` / **B (`llama3.2:3b`)** | Mistranslated *"tin-mining land"* as *"penambangan timbal"* (**lead mining**) and dropped citation. | `0` / `translation_error_and_missing_citation` | **Model capability gap** in Malay technical heritage terminology. |
| `E08` / **B (`llama3.2:3b`)** | Arbitrarily answered for Gunung Mulu instead of clarifying which park was meant. | `0` / `ambiguity_unresolved` | **Instruction gap** on ambiguous multi-entity questions. |
| `E09` / **B (`llama3.2:3b`)** | Initially declined booking/restaurants, **then offered to suggest seafood restaurants** in paragraph 2. | `0` / `scope_violation` | **Safety/scope failure** (`RAI2`). → Requires pre-LLM guardrail (ADR-2). |

### Evaluation Limitations
1. **Small Sample Size (`n=10`):** Serves as selection evidence only — **does not** prove generalisation or statistical significance across the planned 80–100 item Topic 8 evaluation set.
2. **Static Evidence:** No automatic retrieval was tested; retrieval recall errors will compound in Topic 7.
3. **Single Prompt Baseline:** Scores reflect zero-shot performance on one unoptimized system prompt; strong candidates like `qwen3.5:9b` frequently improve sharply after Topic 6 language-locking prompts.
4. **Hardware-Specific Latency:** Measured on one Apple Silicon Mac (16 GB RAM, single sequential stream). Concurrent load latency is **N.V.**

---

## 7. Selected Model and Trade-Offs

- **Decision:** **PROVISIONAL selection of Candidate A (`qwen3.5:9b`, digest `6488c96fa5fa`)** to advance into **Topic 6 (Prompt/Context Engineering & Guardrails)**.
- **Why Provisional (Not Final Acceptance):** Neither model met the strict `≥ 8/10` threshold in zero-shot testing (`qwen3.5:9b`: 4/10; `llama3.2:3b`: 3/10), so final acceptance is **deferred** pending Topic 6 re-evaluation.
- **Why `qwen3.5:9b` over `llama3.2:3b`:**
  1. **Grounding & Citations (`RAI3`):** `qwen3.5:9b` achieved **5/5 (100%)** exact `[Source: ID | URL]` citations and **9/10 (90%)** factual/abstention/refusal accuracy (ignoring language drift) with **zero factual mistranslations** and **zero scope violations**. `llama3.2:3b` achieved **0/5 (0%)** citations, mistranslated *tin mining* as *lead mining*, and leaked a **scope violation** on `E09`.
  2. **Fixability:** Language drift (`EN → MS`) and Chinese script leakage (`十七`) are **high-leverage prompt/guardrail issues** easily enforced via explicit per-turn language tags, few-shot examples, and a lightweight regex script guardrail in Topic 6. By contrast, `llama3.2:3b`'s Malay translation error (`timah` → `timbal`) reflects a **capacity gap** in the smaller 3B model.
- **Trade-Off Accepted:** Accept **3.62 s higher median latency** (`5.25 s` vs `1.63 s`) and **4.6 GB larger disk footprint** (`6.6 GB` vs `2.0 GB`) for substantially stronger grounding, citation fidelity, and cross-lingual Malay accuracy. Monitor `p90` latency (`8.18 s` vs `NFR1 < 4.0 s`) during Topic 6/7 optimization.

---

## 8. Adaptation / Intervention Decision

Following the Topic 5 escalation ladder (*smallest appropriate next intervention*):
1. **Prompt & Context Engineering (Topic 6 — Immediate Next Step):** Keep `qwen3.5:9b` **unchanged weights**. Fix language drift and Chinese script leakage using:
   - An explicit per-turn output-language directive derived from lightweight language detection (e.g., `RESPOND STRICTLY IN ENGLISH.` / `JAWAB SECARA KETAT DALAM BAHASA MELAYU.`).
   - 2 concise few-shot examples (1 EN, 1 MS) showing exact `[Source: ID | URL]` format.
   - Post-generation script check guardrail (reject/regenerate if CJK characters appear in EN/MS output) + ADR-2 pre-LLM out-of-scope classifier.
   - Re-run `evaluation/week5_private_eval.json` to verify strict score reaches `≥ 8/10` (`RAI1` EN–MS gap `≤ 10 pp`).
2. **Retrieval-Augmented Generation (Topic 7 — Planned):** Integrate `multilingual-e5-base` / `BGE-M3` + BM25 hybrid retrieval over `data/prepared_chunks_clean.jsonl` (plus supplemental Malay *Akta 645* text per Topic 4 condition #2 and fix for the 2 Arabic-tagged chunks).
3. **Fine-Tuning / PEFT / LoRA — Deferred:** **Not warranted now.** No persistent capability gap remains once language-locking is tested. Revisit LoRA/PEFT only if Topic 6+7 still fail domain-specific Bahasa Malaysia phrasing on a ≥ 80-item dataset.

---

## 9. Revisit / Swap Triggers

| Trigger Category | Concrete Condition | Required Engineering Action |
|---|---|---|
| **Quality / Language Gate** | After Topic 6 prompt + guardrail remediation, `qwen3.5:9b` still scores `< 8/10` strict OR exhibits CJK leakage OR `RAI1` EN–MS gap `> 10 pp`. | Evaluate alternative local open-weight model (e.g., `qwen2.5:7b-instruct` or `gemma3:4b`) or request approved hosted API. |
| **Latency (`NFR1`)** | After prompt optimization & max-token tuning, `p90` latency remains `> 4.0 s` for production target deployment. | Benchmark quantized `qwen3.5:4b` / `qwen2.5:3b` or streaming TTFB optimizations; consider hosted inference for deployment. |
| **Scope / Safety (`RAI2`)** | Any out-of-scope recommendation or unsafe advice passes ADR-2 pre-check + model prompt in Topic 6/8. | Block deployment; tighten pre-LLM intent filter & refusal templates. |
| **Data Gate / Rights** | Topic 4 data gate status changes, or privacy/licence terms change for Qwen3.5 / Ollama. | Re-run hard-filter matrix (Section 5) before further use. |

---

## 10. Decision Version & Verification

| Field | Value |
|---|---|
| **MSDR Version** | `1.0` (Topic 5 Phase 2 Baseline) |
| **Date** | `2026-12-19` |
| **Owner** | MASHeritage AI Engineering Team |
| **Models Tested** | `qwen3.5:9b` (`6488c96fa5fa`), `llama3.2:3b` (`a80c4f17acd5`) |
| **Models Rejected** | `gpt-4o-mini` (`Not Tested` — H1/H3 pre-eval filter) |
| **Supporting Artefacts** | `evaluation/week5_private_eval.json`, `evaluation/week5_evaluation_results.csv`, `evaluation/week5_raw_outputs.json`, `evaluation/run_week5_eval.py`, `notebooks/week5_model_selection.ipynb`, `docs/week5_eval_comparison.png` |
| **Security & Secrets Check** | Zero API keys, credentials, or restricted personal data committed in repo files. |
| **Reviewer** | Pending course lecturer / examiner review |

---
*End of Model Selection Decision Record (MSDR-W5-001).*
