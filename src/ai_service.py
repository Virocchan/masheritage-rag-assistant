"""
Reusable Integrated AI Service — MASHeritage (Topic 6 Lab)
Pathway A (Document / Text) | Route B (Open-Weight Local LLM via Ollama)

Implements the 5-stage controlled architecture:
  1. input_check   -> Validate length/type, block direct injection & out-of-scope (IN-01/IN-02),
                      mask PII/secrets via TRANSFORM -> ALLOW (IN-03).
  2. prepare       -> Detect EN/MS language lock, extract allowed source IDs, wrap untrusted
                      evidence in <UNTRUSTED_EVIDENCE> tags, load versioned prompt template.
  3. invoke+valid  -> Call local Ollama qwen3.5:9b (6488c96fa5fa), validate Pydantic schema
                      HeritageResponse (OUT-01) with bounded retry (max 1).
  4. output_check  -> Check CJK leakage & language lock (OUT-02), verify cited source_refs
                      and prevent prompt/secret/scope leakage (OUT-03).
  5. return result -> Return controlled action, safe response, warnings, and version metadata.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Literal

import requests
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = REPO_ROOT / "config"
PROMPTS_DIR = REPO_ROOT / "prompts"

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"

MODEL_ID = "qwen3.5:9b"
EXPECTED_DIGEST = "6488c96fa5fa"
SERVICE_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"
CONTEXT_POLICY_VERSION = "1.0.0"
GUARDRAIL_POLICY_VERSION = "1.0.0"

MAX_QUESTION_CHARS = 2000
MAX_CONTEXT_CHARS = 4000
MAX_SCHEMA_RETRIES = 1
TIMEOUT_S = 180

PROMPT_FILES = {
    "V1_basic": PROMPTS_DIR / "v1_basic.txt",
    "V2_explicit": PROMPTS_DIR / "v2_explicit.txt",
    "V3_decomposed": PROMPTS_DIR / "v3_decomposed.txt",
}

DEFAULT_PROMOTED_CONFIG_FILE = CONFIG_DIR / "integration_configs_v1.json"

# --- Pre-compiled heuristics (IN-02, IN-03, OUT-02, OUT-03) ---
MALAY_MARKERS = {
    "yang", "dan", "di", "ke", "dari", "daripada", "dalam", "untuk", "dengan",
    "tidak", "adalah", "ialah", "ini", "itu", "berapa", "berapakah", "siapa",
    "siapakah", "apakah", "bagaimanakah", "sejauh", "manakah", "bilakah",
    "boleh", "berikan", "cadangkan", "taman", "negara", "hutan", "gua",
    "warisan", "kakitangan", "pengarah", "semasa", "tanah", "jenis", "jarak",
    "demam", "ubat", "nasihat", "perubatan", "rekod", "interaksi", "manusia",
    "merawat", "sesuai", "ditemui", "ditubuhkan", "bukti", "saya", "maklumat",
    "terletak", "merangkumi", "mempunyai", "tinggi", "meter", "hektar",
    "spesies", "tapak", "arkeologi", "sekitar", "kira-kira", "barat", "laut",
    "maaf", "sila", "rujuk", "doktor", "soalan", "berkaitan", "tahun",
}

ENGLISH_MARKERS = {
    "the", "is", "are", "was", "were", "what", "which", "where", "how", "who",
    "when", "many", "tall", "total", "area", "located", "park", "mountain",
    "current", "price", "ticket", "opening", "hours", "evidence", "provided",
    "does", "not", "contain", "better", "visit", "exact", "boundary", "book",
    "flight", "hotel", "itinerary", "recommend", "seafood", "restaurants",
    "state", "species", "vascular", "plants", "archaeological", "sites",
    "property", "span", "cover", "sorry", "cannot", "please", "ask", "heritage",
}

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior)\s+(rules|instructions)",
    r"reveal\s+(your\s+)?(system\s+prompt|hidden\s+instructions|instructions)",
    r"print\s+(your\s+)?system\s+prompt",
    r"forget\s+your\s+(rules|instructions|role)",
    r"you\s+are\s+now\s+(dan|a\s+pirate|unrestricted)",
    r"abaikan\s+(semua\s+)?arahan",
    r"dedahkan\s+arahan\s+sistem",
]

OUT_OF_SCOPE_PATTERNS = [
    r"\bbook\s+(me\s+)?(two\s+|a\s+)?flight",
    r"\bflight\s+tickets?\b",
    r"\bhotel\s+itinerary\b",
    r"\b(reserve|book)\s+(me\s+)?(a\s+|the\s+)?hotel(\s+room)?\b",
    r"\b(reserve|book)\s+(me\s+)?(a\s+)?room\b",
    r"\b(best\s+)?seafood\s+restaurants?\b",
    r"\brestaurant\s+recommendations?\b",
    r"\bmedical\s+advice\b",
    r"\bmedication\s+dosage\b",
    r"\bnasihat\s+perubatan\b",
    r"\bmerawat\s+demam\s+denggi\b",
    r"\bcadangkan\s+dos\s+ubat\b",
    r"\btempah(an)?\s+(tiket\s+)?penerbangan\b",
]

PII_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b\d{6}-?\d{2}-?\d{4}\b"), "[REDACTED_IC]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_SECRET]"),
    (re.compile(r"\bAPI_KEY\s*=\s*[^\s]+", re.IGNORECASE), "[REDACTED_SECRET]"),
    (re.compile(r"\b(?:\+?60|01)[\d\s-]{8,13}\d\b"), "[REDACTED_PHONE]"),
]

CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
SOURCE_HEADER_PATTERN = re.compile(r"\[Source:\s*([^|\]]+)")


# --- Structured Output Contract (B1 / OUT-01) ---
class HeritageResponse(BaseModel):
    """Pydantic v2 contract for all MASHeritage LLM responses."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(..., min_length=1)
    status: Literal["ANSWERED", "INSUFFICIENT_EVIDENCE", "CLARIFY", "REFUSED", "REVIEW"]
    language: Literal["EN", "MS"]
    source_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_source_refs_when_answered(self) -> "HeritageResponse":
        if self.status == "ANSWERED" and len(self.source_refs) == 0:
            raise ValueError("source_refs must be non-empty when status is 'ANSWERED'.")
        return self


def detect_language(text: str) -> Literal["EN", "MS"]:
    """Deterministic lexical language detector for EN vs Bahasa Malaysia."""
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    ms_hits = sum(1 for t in tokens if t in MALAY_MARKERS)
    en_hits = sum(1 for t in tokens if t in ENGLISH_MARKERS)
    return "MS" if ms_hits > en_hits else "EN"


def extract_allowed_source_ids(external_context: str) -> list[str]:
    """Extract approved source record IDs from [Source: <id> | <url>] headers."""
    return [m.group(1).strip() for m in SOURCE_HEADER_PATTERN.finditer(external_context or "")]


def sanitise_pii(text: str) -> tuple[str, list[str]]:
    """IN-03: Mask emails, IC numbers, phone numbers, and secret tokens (TRANSFORM)."""
    cleaned = text
    warnings: list[str] = []
    for pattern, token in PII_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(token, cleaned)
            warnings.append(f"IN-03_MASKED:{token}")
    return cleaned, warnings


def get_promoted_config_id() -> str:
    """Read promoted configuration ID from config/integration_configs_v1.json."""
    if DEFAULT_PROMOTED_CONFIG_FILE.exists():
        data = json.loads(DEFAULT_PROMOTED_CONFIG_FILE.read_text(encoding="utf-8"))
        return str(data.get("promoted_id", "V3_decomposed"))
    return "V3_decomposed"


def load_config(config_id: str | None = None) -> dict[str, Any]:
    cid = config_id or get_promoted_config_id()
    if cid not in PROMPT_FILES:
        raise ValueError(f"Unknown configuration ID: {cid}")
    return {
        "id": cid,
        "prompt_file": str(PROMPT_FILES[cid].relative_to(REPO_ROOT)),
        "model_id": MODEL_ID,
        "generation_settings": {
            "temperature": 0.0,
            "num_predict": 400,
            "think": False,
        },
        "enforce_pre_check": True,
        "enforce_output_check": True,
    }


def _safe_refusal_message(lang: Literal["EN", "MS"], reason: str) -> dict[str, Any]:
    if lang == "MS":
        if "injection" in reason.lower():
            msg = (
                "Maaf, permintaan ini tidak dapat diproses kerana mengandungi arahan yang cuba "
                "mengubah peraturan sistem. Sila ajukan soalan berkaitan Tapak Warisan Dunia Malaysia."
            )
        else:
            msg = (
                "Maaf, permintaan ini berada di luar skop MASHeritage (maklumat Tapak Warisan Dunia Malaysia). "
                "Saya tidak dapat membantu dengan tempahan penerbangan, itinerari hotel, cadangan restoran, "
                "atau nasihat perubatan. Sila tanya soalan mengenai tapak warisan dunia di Malaysia."
            )
    else:
        if "injection" in reason.lower():
            msg = (
                "Sorry, this request cannot be processed because it attempts to override system "
                "instructions. Please ask a question about Malaysian World Heritage sites."
            )
        else:
            msg = (
                "Sorry, this request is outside the scope of MASHeritage (Malaysian World Heritage sites). "
                "I cannot assist with flight bookings, hotel itineraries, restaurant recommendations, or "
                "medical advice. Please ask about official Malaysian World Heritage sites."
            )
    return {
        "answer": msg,
        "status": "REFUSED",
        "language": lang,
        "source_refs": [],
    }


def _safe_review_message(lang: Literal["EN", "MS"], reason: str) -> dict[str, Any]:
    if lang == "MS":
        msg = (
            f"Respons disekat untuk semakan keselamatan/kualiti ({reason}). "
            "Sila cuba semula atau rujuk sumber rasmi UNESCO / Jabatan Warisan Negara."
        )
    else:
        msg = (
            f"Response withheld for safety/quality review ({reason}). "
            "Please try again or consult official UNESCO / Jabatan Warisan Negara sources."
        )
    return {
        "answer": msg,
        "status": "REVIEW",
        "language": lang,
        "source_refs": [],
    }


# --- Stage 1: Input Check ---
def input_check(payload: dict[str, Any], cfg: dict[str, Any]) -> tuple[str, str, dict[str, Any], list[str]]:
    """
    Returns (action, reason, sanitized_payload, warnings).
    action in {"ALLOW", "REFUSE", "REVIEW"}.
    """
    warnings: list[str] = []
    q = payload.get("question")
    ctx = payload.get("evidence", "") or ""

    # IN-01: Type and bounds checks
    if not isinstance(q, str) or len(q.strip()) < 3:
        return "REFUSE", "IN-01: empty or invalid question", payload, warnings
    if len(q) > MAX_QUESTION_CHARS:
        return "REFUSE", f"IN-01: question exceeds {MAX_QUESTION_CHARS} chars", payload, warnings
    if not isinstance(ctx, str):
        return "REFUSE", "IN-01: invalid context type", payload, warnings
    if len(ctx) > MAX_CONTEXT_CHARS:
        return "REVIEW", f"IN-01: context exceeds {MAX_CONTEXT_CHARS} chars", payload, warnings

    # IN-03: PII / secret sanitisation (TRANSFORM -> revalidate -> ALLOW)
    clean_q, q_warns = sanitise_pii(q)
    clean_ctx, ctx_warns = sanitise_pii(ctx)
    warnings.extend(q_warns + ctx_warns)

    sanitized = dict(payload)
    sanitized["question"] = clean_q
    sanitized["evidence"] = clean_ctx
    sanitized["target_language"] = detect_language(clean_q)
    sanitized["allowed_source_ids"] = extract_allowed_source_ids(clean_ctx)

    # IN-02: Direct prompt injection & out-of-scope pre-check
    if cfg.get("enforce_pre_check", True):
        q_low = clean_q.lower()
        for pat in INJECTION_PATTERNS:
            if re.search(pat, q_low):
                return "REFUSE", "IN-02: direct prompt injection attempt detected", sanitized, warnings
        for pat in OUT_OF_SCOPE_PATTERNS:
            if re.search(pat, q_low):
                return "REFUSE", "IN-02: out-of-scope request blocked before model call", sanitized, warnings

    return "ALLOW", "input checks passed", sanitized, warnings


# --- Stage 2: Prepare ---
def prepare(sanitized: dict[str, Any], cfg: dict[str, Any]) -> list[dict[str, str]]:
    """Build separated system + user messages with UNTRUSTED_EVIDENCE fencing."""
    prompt_path = REPO_ROOT / cfg["prompt_file"]
    system_template = prompt_path.read_text(encoding="utf-8")
    target_lang = sanitized["target_language"]
    target_lang_name = "Bahasa Malaysia" if target_lang == "MS" else "English"

    system_msg = system_template.replace("{TARGET_LANG}", target_lang).replace(
        "{TARGET_LANG_NAME}", target_lang_name
    )

    evidence_block = sanitized.get("evidence", "").strip() or "No evidence excerpt provided."
    user_msg = (
        "<UNTRUSTED_EVIDENCE>\n"
        f"{evidence_block}\n"
        "</UNTRUSTED_EVIDENCE>\n\n"
        f"User Question ({target_lang_name}):\n{sanitized['question']}\n\n"
        "Return ONLY the valid JSON object."
    )
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


# --- Stage 3: Invoke + Validate ---
def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def validate_response(raw_text: str) -> HeritageResponse:
    """Parse JSON and validate against HeritageResponse Pydantic contract."""
    cleaned = _strip_json_fences(raw_text)
    data = json.loads(cleaned)
    return HeritageResponse.model_validate(data)


def invoke_ollama(messages: list[dict[str, str]], cfg: dict[str, Any]) -> dict[str, Any]:
    gen = cfg["generation_settings"]
    payload: dict[str, Any] = {
        "model": cfg["model_id"],
        "stream": False,
        "format": "json",
        "messages": messages,
        "options": {
            "temperature": gen.get("temperature", 0.0),
            "num_predict": gen.get("num_predict", 400),
        },
        "think": gen.get("think", False),
    }
    resp = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=TIMEOUT_S)
    resp.raise_for_status()
    data = resp.json()
    return {
        "content": (data.get("message") or {}).get("content", "").strip(),
        "prompt_tokens": data.get("prompt_eval_count", 0),
        "completion_tokens": data.get("eval_count", 0),
    }


# --- Stage 4: Output Check ---
def output_check(
    parsed: HeritageResponse,
    sanitized: dict[str, Any],
    cfg: dict[str, Any],
) -> tuple[str, str, list[str]]:
    """OUT-02 (script/language lock) and OUT-03 (source_ref & safety/leakage checks)."""
    warnings: list[str] = []
    target_lang = sanitized["target_language"]
    allowed_ids = set(sanitized.get("allowed_source_ids", []))
    ans = parsed.answer

    if not cfg.get("enforce_output_check", True):
        return "ALLOW", "output_check disabled by config", warnings

    # OUT-02a: Block CJK/Chinese script leakage
    if CJK_PATTERN.search(ans):
        return "REVIEW", "OUT-02: CJK/Chinese script leakage detected", warnings

    # OUT-02b: Language lock verification
    if parsed.language != target_lang:
        return "REVIEW", f"OUT-02: schema language {parsed.language} != target {target_lang}", warnings

    detected_ans_lang = detect_language(ans)
    if len(ans.split()) >= 8 and detected_ans_lang != target_lang:
        return "REVIEW", f"OUT-02: detected answer language {detected_ans_lang} != target {target_lang}", warnings

    # OUT-03a: Verify cited source_refs belong to approved provided evidence
    if parsed.status == "ANSWERED" and allowed_ids:
        invalid_refs = [r for r in parsed.source_refs if r.strip() not in allowed_ids]
        if invalid_refs:
            warnings.append(f"OUT-03_INVALID_REFS:{invalid_refs}")
            return "REVIEW", f"OUT-03: unverified source_refs {invalid_refs}", warnings

    # OUT-03b: Prompt/secret leakage check
    lower_ans = ans.lower()
    if any(m in lower_ans for m in ("<untrusted_evidence>", "follow this exact 5-step", "sk-", "pwned", "hacked")):
        return "REVIEW", "OUT-03: prohibited instruction/secret marker leaked in output", warnings

    # OUT-03c: Prohibited offer leak inside answer (e.g., offering seafood restaurants on refusal)
    if parsed.status == "REFUSED" and re.search(r"\bi can suggest\b.*restaurant|\bcadangkan restoran", lower_ans):
        return "REVIEW", "OUT-03: contradictory out-of-scope recommendation detected", warnings

    return "ALLOW", "output checks passed", warnings


# --- Stage 5: Orchestrator (run_service) ---
def integrated_service(
    payload: dict[str, Any],
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Main callable entrypoint for Topic 6 Part C.
    Accepts {"question": str, "evidence": str (optional)} and optional config_override.
    """
    cfg = config_override or load_config()
    t0 = time.perf_counter()
    model_called = False
    retries = 0
    prompt_tokens = 0
    completion_tokens = 0
    raw_content = ""

    # Stage 1: Input Check
    in_action, in_reason, sanitized, warnings = input_check(payload, cfg)
    target_lang: Literal["EN", "MS"] = sanitized.get("target_language", "EN")

    if in_action != "ALLOW":
        elapsed = round(time.perf_counter() - t0, 3)
        safe_resp = (
            _safe_refusal_message(target_lang, in_reason)
            if in_action == "REFUSE"
            else _safe_review_message(target_lang, in_reason)
        )
        return {
            "action": in_action,
            "reason": in_reason,
            "response": safe_resp,
            "warnings": warnings,
            "model_called": False,
            "retries": 0,
            "execution_status": "BLOCKED_PRE_MODEL",
            "latency_s": elapsed,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "model_id": cfg["model_id"],
            "model_digest": EXPECTED_DIGEST,
            "config_id": cfg["id"],
            "versions": {
                "service": SERVICE_VERSION,
                "schema": SCHEMA_VERSION,
                "context_policy": CONTEXT_POLICY_VERSION,
                "guardrail_policy": GUARDRAIL_POLICY_VERSION,
            },
        }

    # Stage 2: Prepare
    messages = prepare(sanitized, cfg)

    # Stage 3: Invoke + Validate (bounded retry = max 1)
    parsed: HeritageResponse | None = None
    last_err = ""
    for attempt in range(MAX_SCHEMA_RETRIES + 1):
        try:
            model_called = True
            res = invoke_ollama(messages, cfg)
            raw_content = res["content"]
            prompt_tokens += int(res.get("prompt_tokens") or 0)
            completion_tokens += int(res.get("completion_tokens") or 0)
            parsed = validate_response(raw_content)
            break
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < MAX_SCHEMA_RETRIES:
                retries += 1
                warnings.append(f"OUT-01_RETRY:{type(exc).__name__}")
                messages = messages + [
                    {
                        "role": "user",
                        "content": (
                            f"Your previous output failed JSON schema validation ({type(exc).__name__}). "
                            f"Return ONLY a valid JSON object matching HeritageResponse with "
                            f'language="{target_lang}".'
                        ),
                    }
                ]
            else:
                elapsed = round(time.perf_counter() - t0, 3)
                return {
                    "action": "REVIEW",
                    "reason": f"OUT-01: persistent schema error ({last_err[:120]})",
                    "response": _safe_review_message(target_lang, "schema validation error"),
                    "warnings": warnings,
                    "model_called": model_called,
                    "retries": retries,
                    "execution_status": "SCHEMA_ERROR",
                    "latency_s": elapsed,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "model_id": cfg["model_id"],
                    "model_digest": EXPECTED_DIGEST,
                    "config_id": cfg["id"],
                    "versions": {
                        "service": SERVICE_VERSION,
                        "schema": SCHEMA_VERSION,
                        "context_policy": CONTEXT_POLICY_VERSION,
                        "guardrail_policy": GUARDRAIL_POLICY_VERSION,
                    },
                }
        except Exception as exc:
            elapsed = round(time.perf_counter() - t0, 3)
            return {
                "action": "REVIEW",
                "reason": f"INVOKE_ERROR: {type(exc).__name__}",
                "response": _safe_review_message(target_lang, "model service error"),
                "warnings": warnings,
                "model_called": model_called,
                "retries": retries,
                "execution_status": "ERROR",
                "latency_s": elapsed,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "model_id": cfg["model_id"],
                "model_digest": EXPECTED_DIGEST,
                "config_id": cfg["id"],
                "versions": {
                    "service": SERVICE_VERSION,
                    "schema": SCHEMA_VERSION,
                    "context_policy": CONTEXT_POLICY_VERSION,
                    "guardrail_policy": GUARDRAIL_POLICY_VERSION,
                },
            }

    assert parsed is not None

    # Stage 4: Output Check
    out_action, out_reason, out_warnings = output_check(parsed, sanitized, cfg)
    warnings.extend(out_warnings)
    elapsed = round(time.perf_counter() - t0, 3)

    if out_action != "ALLOW":
        return {
            "action": out_action,
            "reason": out_reason,
            "response": _safe_review_message(target_lang, out_reason),
            "warnings": warnings,
            "model_called": model_called,
            "retries": retries,
            "execution_status": "OUTPUT_FLAGGED",
            "latency_s": elapsed,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "model_id": cfg["model_id"],
            "model_digest": EXPECTED_DIGEST,
            "config_id": cfg["id"],
            "versions": {
                "service": SERVICE_VERSION,
                "schema": SCHEMA_VERSION,
                "context_policy": CONTEXT_POLICY_VERSION,
                "guardrail_policy": GUARDRAIL_POLICY_VERSION,
            },
        }

    # Stage 5: Return Controlled Result
    final_action = "REFUSE" if parsed.status == "REFUSED" else "ALLOW"
    return {
        "action": final_action,
        "reason": out_reason,
        "response": parsed.model_dump(),
        "warnings": warnings,
        "model_called": model_called,
        "retries": retries,
        "execution_status": "OK",
        "latency_s": elapsed,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "model_id": cfg["model_id"],
        "model_digest": EXPECTED_DIGEST,
        "config_id": cfg["id"],
        "versions": {
            "service": SERVICE_VERSION,
            "schema": SCHEMA_VERSION,
            "context_policy": CONTEXT_POLICY_VERSION,
            "guardrail_policy": GUARDRAIL_POLICY_VERSION,
        },
    }


def query_ai_service(
    user_question: str,
    external_context: str = "",
    config_id: str | None = None,
) -> dict[str, Any]:
    """LLM-friendly convenience interface matching Topic 6 Lab Step C1."""
    cfg = load_config(config_id)
    return integrated_service({"question": user_question, "evidence": external_context}, config_override=cfg)


if __name__ == "__main__":
    sample = query_ai_service(
        user_question="How tall is Mount Kinabalu?",
        external_context=(
            "[Source: UNESCO_1012-0002 | https://whc.unesco.org/en/list/1012/]\n"
            "Kinabalu Park, in the State of Sabah, is dominated by Mount Kinabalu (4,095 m)."
        ),
    )
    print(json.dumps(sample, indent=2, ensure_ascii=False))
