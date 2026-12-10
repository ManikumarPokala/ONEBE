#!/usr/bin/env python3
"""No paid AI APIs (CLAUDE.md Rule 1).

Fails if a lockfile pulls in a hosted-AI vendor SDK, or if source code references a paid AI
API host. ONEBE talks to its own vLLM server through the OpenAI-compatible HTTP protocol with
its own client (ADR 0005), so no vendor SDK is needed.

    python3 scripts/check_no_paid_ai.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DENIED_PACKAGES = {
    # Python (PyPI)
    "openai", "anthropic", "google-generativeai", "google-genai", "google-cloud-aiplatform",
    "vertexai", "cohere", "mistralai", "groq", "replicate", "together", "fireworks-ai",
    "elevenlabs", "assemblyai", "deepgram-sdk", "ai21", "voyageai", "huggingface-hub[inference]",
    "langchain-openai", "langchain-anthropic", "langchain-google-genai", "litellm",
    # npm
    "@anthropic-ai/sdk", "@google/generative-ai", "@google/genai", "@google-cloud/vertexai",
    "@mistralai/mistralai", "cohere-ai", "groq-sdk", "@ai-sdk/openai", "@ai-sdk/anthropic",
    "@ai-sdk/google", "@langchain/openai", "@langchain/anthropic",
}

DENIED_HOSTS = re.compile(
    r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com"
    r"|aiplatform\.googleapis\.com|api\.cohere\.(ai|com)|api\.mistral\.ai|api\.groq\.com"
    r"|api\.elevenlabs\.io|api\.replicate\.com|api\.together\.xyz|api-inference\.huggingface\.co"
    r"|api\.fireworks\.ai|api\.deepgram\.com|api\.assemblyai\.com"
)

LOCKFILES = ["apps/api/uv.lock", "contracts/uv.lock", "pnpm-lock.yaml"]
SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".yaml", ".yml", ".toml", ".env"}
SKIP_PARTS = {"node_modules", ".venv", "dist", ".git", "playwright-report", "test-results"}
THIS_FILE = Path(__file__).resolve()


def locked_names(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    if path.name == "uv.lock":
        return {m.lower() for m in re.findall(r'^name = "([^"]+)"', text, re.MULTILINE)}
    # pnpm-lock.yaml: package keys look like "  /name@1.2.3:" or "  '@scope/name@1.2.3':"
    names = re.findall(r"^\s{2}'?(@?[^@\s'/][^@\s']*(?:/[^@\s']+)?)@", text, re.MULTILINE)
    return {n.lower() for n in names}


def tracked_files() -> list[Path]:
    output = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout
    return [ROOT / line for line in output.splitlines() if line]


def main() -> int:
    problems: list[str] = []
    for lockfile in LOCKFILES:
        path = ROOT / lockfile
        if path.exists():
            for name in sorted(locked_names(path) & {p.lower() for p in DENIED_PACKAGES}):
                problems.append(f"{lockfile}: paid AI SDK '{name}'")
    for path in tracked_files():
        if path.resolve() == THIS_FILE or path.suffix not in SOURCE_SUFFIXES:
            continue
        if SKIP_PARTS & set(path.parts) or not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if DENIED_HOSTS.search(line):
                problems.append(f"{path.relative_to(ROOT)}:{number}: paid AI API host")
    if problems:
        print("No-paid-AI check FAILED (CLAUDE.md Rule 1):")
        print("\n".join(f"  {p}" for p in problems))
        return 1
    print("No-paid-AI check passed: no vendor AI SDKs in lockfiles, no paid AI hosts in source.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
