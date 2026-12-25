"""Lightweight Gemini API connection check script.

Loads configuration from environment variables via python-dotenv and verifies
connectivity and structured JSON output using the google-genai SDK.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

PLACEHOLDER_KEY = "your_google_ai_studio_api_key_here"
DEFAULT_EXTRACTION_MODEL = "gemini-3.5-flash-lite"
DEFAULT_CODEGEN_MODEL = "gemini-3.8-flash"


class ConnectionCheckResponse(BaseModel):
    """Minimal structured schema used to verify Gemini JSON output."""

    status: str
    message: str


def main() -> int:
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    extraction_model = (
        os.getenv("GEMINI_EXTRACTION_MODEL", DEFAULT_EXTRACTION_MODEL).strip()
        or DEFAULT_EXTRACTION_MODEL
    )
    codegen_model = (
        os.getenv("GEMINI_CODEGEN_MODEL", DEFAULT_CODEGEN_MODEL).strip()
        or DEFAULT_CODEGEN_MODEL
    )

    if not api_key or api_key == PLACEHOLDER_KEY:
        print(
            "ERROR: GEMINI_API_KEY is missing or still set to the placeholder value.\n"
            "Copy .env.example to .env and set a valid Google AI Studio API key.",
            file=sys.stderr,
        )
        return 1

    print(f"Configured extraction model : {extraction_model}")
    print(f"Configured codegen model    : {codegen_model}")
    print(f"Testing connection with     : {extraction_model}")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=extraction_model,
            contents='Respond with status="ok" and a brief greeting message.',
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ConnectionCheckResponse,
                temperature=0.0,
            ),
        )
        parsed = ConnectionCheckResponse.model_validate_json(response.text)
        print(f"PASS: status={parsed.status!r}, message={parsed.message!r}")
        return 0
    except Exception as exc:
        print(f"FAIL: Gemini API check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
