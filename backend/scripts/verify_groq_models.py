"""Verify configured Groq primary and fallback models exist for the configured GROQ_API_KEY."""

import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import httpx

GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"


def main() -> int:
    backend_dir = Path(__file__).resolve().parents[1]
    load_dotenv(backend_dir / ".env")

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    primary_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    fallback_model = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b").strip()

    if not api_key or api_key == "your_groq_api_key_here":
        print("ERROR: GROQ_API_KEY is not set (or still has the placeholder value).")
        return 1

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(
                GROQ_MODELS_URL,
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.RequestError as exc:
        print(f"ERROR: Failed to reach Groq API: {exc}")
        return 1

    if resp.status_code != 200:
        print(f"ERROR: Groq API returned HTTP {resp.status_code}: {resp.text[:300]}")
        return 1

    payload = resp.json()
    available_ids = sorted(
        item.get("id", "")
        for item in payload.get("data", [])
        if isinstance(item, dict) and item.get("id")
    )
    available_set = set(available_ids)

    missing = [
        model_id
        for model_id in (primary_model, fallback_model)
        if model_id not in available_set
    ]

    if missing:
        print(f"ERROR: Configured model(s) not available for this API key: {', '.join(missing)}")
        print("Available model IDs:")
        for mid in available_ids:
            print(f"  - {mid}")
        return 1

    print(f"OK: Primary model '{primary_model}' is available.")
    print(f"OK: Fallback model '{fallback_model}' is available.")
    print(f"Total models accessible with this key: {len(available_ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
