#!/usr/bin/env python3
"""Long-context canary for the muse-glimmer-15-30b Splash profile.

Sends filler text with a needle at increasing prompt sizes and reports whether
the model retrieves it, plus prefill and decode rates. Writes a JSON evidence
file next to the script. Sizes are in words; this tokenizer yields roughly 3.6
tokens per word, so 60000 words stays inside the 262144-token window.
"""
from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8088"
NEEDLE = "O codigo secreto do canario e MUSE_GLIMMER-4417-SIGMA."
SIZES = (5_000, 30_000, 60_000)


def main() -> int:
    key = (ROOT / "state/api-key").read_text().strip()
    random.seed(7)
    words = [f"w{i}" for i in range(300)]

    def filler(n: int) -> str:
        return " ".join(random.choice(words) for _ in range(n))

    results = []
    for target in SIZES:
        body = f"{filler(target - 12)} {NEEDLE} {filler(20)}"
        payload = {
            "model": "muse-glimmer-15-30b",
            "messages": [
                {
                    "role": "user",
                    "content": body + "\n\nQual e o codigo secreto do canario? Responda so o codigo.",
                }
            ],
            "max_tokens": 400,
            "temperature": 1.0,
            "top_p": 0.95,
        }
        request = urllib.request.Request(
            URL + "/v1/chat/completions",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json", "Authorization": "Bearer " + key},
        )
        started = time.time()
        try:
            response = json.load(urllib.request.urlopen(request, timeout=3600))
        except urllib.error.HTTPError as exc:
            results.append({"words": target, "error": exc.read().decode()[:200]})
            print(f"words={target}: {results[-1]['error']}")
            continue
        elapsed = time.time() - started
        usage = response.get("usage", {})
        message = response["choices"][0]["message"]
        answer = (message.get("content") or "").strip()
        reasoning = (message.get("reasoning_content") or "").strip()
        found = "4417" in answer or "4417" in reasoning
        prompt_tokens = usage.get("prompt_tokens") or 0
        completion_tokens = usage.get("completion_tokens") or 0
        row = {
            "words": target,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "wall_seconds": round(elapsed, 1),
            "effective_tokens_per_second": round((prompt_tokens + completion_tokens) / max(elapsed, 1e-6)),
            "needle_found": found,
            "answer": answer[:120],
        }
        results.append(row)
        print(json.dumps(row, ensure_ascii=False))

    evidence = ROOT / "context-canary-results.json"
    evidence.write_text(json.dumps({"url": URL, "sizes": results}, indent=2) + "\n")
    print(f"evidence: {evidence}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
