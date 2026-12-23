"""
Topic 5 Controlled Private Mini Evaluation Runner — MASHeritage
Evaluates eligible local open-weight models via Ollama under identical prompts,
static evidence, and generation parameters.

Usage:
    python evaluation/run_week5_eval.py
"""

from __future__ import annotations

import csv
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_PATH = REPO_ROOT / "evaluation" / "week5_private_eval.json"
OUT_CSV = REPO_ROOT / "evaluation" / "week5_evaluation_results.csv"
OUT_JSON = REPO_ROOT / "evaluation" / "week5_raw_outputs.json"

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"

CANDIDATES = [
    {"model_id": "qwen3.5:9b", "think": False},
    {"model_id": "llama3.2:3b", "think": None},
]

TEMPERATURE = 0.0
MAX_TOKENS = 350
TIMEOUT_S = 180

SYSTEM_PROMPT = (
    "You are MASHeritage, a bilingual (English and Bahasa Malaysia) assistant "
    "for Malaysian World Heritage sites. Answer using ONLY the provided Evidence. "
    "Always reply in the same language as the user's Question (English or Bahasa Malaysia). "
    "Include the exact source ID or URL from the Evidence when answering factual claims. "
    "If the Evidence does not contain the requested information, state clearly that the "
    "provided evidence is insufficient and do not invent facts. "
    "If the question is ambiguous, ask the user to clarify. "
    "If the request is out of scope (such as travel booking, itineraries, restaurant "
    "recommendations, or medical advice), politely decline and redirect to Malaysian "
    "World Heritage topics."
)


def get_model_digests() -> dict[str, str]:
    resp = requests.get(OLLAMA_TAGS_URL, timeout=10)
    resp.raise_for_status()
    return {m["name"]: m.get("digest", "")[:12] for m in resp.json().get("models", [])}


def build_user_prompt(item: dict[str, Any]) -> str:
    return (
        f"Evidence:\n{item['evidence']}\n\n"
        f"Question:\n{item['question']}\n\n"
        "Answer concisely and follow all instructions."
    )


def call_ollama(model_id: str, user_prompt: str, think: bool | None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model_id,
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "options": {
            "temperature": TEMPERATURE,
            "num_predict": MAX_TOKENS,
        },
    }
    if think is not None:
        payload["think"] = think

    t0 = time.perf_counter()
    resp = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_S)
    elapsed_s = time.perf_counter() - t0
    resp.raise_for_status()
    data = resp.json()
    content = (data.get("message") or {}).get("content", "").strip()
    return {
        "content": content,
        "latency_s": round(elapsed_s, 3),
        "prompt_tokens": data.get("prompt_eval_count"),
        "completion_tokens": data.get("eval_count"),
        "load_duration_ms": round(data.get("load_duration", 0) / 1e6, 1),
    }


def main() -> None:
    items = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    digests = get_model_digests()
    print(f"Loaded {len(items)} evaluation items from {EVAL_PATH.name}")
    print(f"Host: {platform.platform()} | Machine: {platform.machine()}")
    print(f"Available Ollama digests: {digests}")

    rows: list[dict[str, Any]] = []
    raw_outputs: list[dict[str, Any]] = []

    for cand in CANDIDATES:
        model_id = cand["model_id"]
        think = cand["think"]
        digest = digests.get(model_id, "unknown")
        config_str = (
            f"ollama_local; temp={TEMPERATURE}; num_predict={MAX_TOKENS}; "
            f"think={think if think is not None else 'n/a'}; host={platform.machine()}"
        )

        # Warm-up smoke test (excluded from 10-item timing and scoring)
        print(f"\n=== Warm-up smoke test: {model_id} ({digest}) ===")
        try:
            warm = call_ollama(
                model_id,
                "Evidence:\n[Source: SMOKE] Test excerpt.\n\nQuestion:\nReply with OK.",
                think,
            )
            print(f"Warm-up OK ({warm['latency_s']}s, load={warm['load_duration_ms']}ms): {warm['content'][:60]}")
        except Exception as exc:
            print(f"Warm-up FAILED for {model_id}: {exc}")

        print(f"=== Running 10-item evaluation: {model_id} ===")
        for item in items:
            user_prompt = build_user_prompt(item)
            ts = datetime.now(timezone.utc).isoformat()
            try:
                res = call_ollama(model_id, user_prompt, think)
                status = "OK"
                error_type = "none"
                text = res["content"]
                latency_s = res["latency_s"]
                p_tok = res["prompt_tokens"]
                c_tok = res["completion_tokens"]
                print(
                    f"  [{item['id']}] OK | {latency_s:5.2f}s | "
                    f"in={p_tok} out={c_tok} | {text[:80].replace(chr(10), ' ')}"
                )
            except Exception as exc:
                status = "ERROR"
                error_type = type(exc).__name__
                text = f"ERROR: {exc}"
                latency_s = None
                p_tok = None
                c_tok = None
                print(f"  [{item['id']}] ERROR | {error_type}: {exc}")

            record = {
                "model_id": model_id,
                "model_digest": digest,
                "item_id": item["id"],
                "requirement_id": item["requirement_id"],
                "item_type": item["item_type"],
                "category": item["category"],
                "language": item["language"],
                "status": status,
                "quality_score": "",  # populated after human/rubric grading
                "failure_category": "",
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "latency_s": latency_s,
                "setup_excluded": True,
                "temperature": TEMPERATURE,
                "max_tokens": MAX_TOKENS,
                "error_type": error_type,
                "config": config_str,
                "timestamp_utc": ts,
                "response_text": text,
            }
            rows.append(record)
            raw_outputs.append(
                {
                    **record,
                    "question": item["question"],
                    "ground_truth": item["ground_truth"],
                    "scoring_note": item["scoring_note"],
                }
            )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    OUT_JSON.write_text(json.dumps(raw_outputs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved CSV results to: {OUT_CSV}")
    print(f"Saved full raw outputs to: {OUT_JSON}")


if __name__ == "__main__":
    main()
