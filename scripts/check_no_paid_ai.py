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
    # Cloud vendors' hosted models and speech (paid per call)
    "azure-ai-openai", "azure-ai-inference", "azure-cognitiveservices-speech",
    "google-cloud-texttospeech", "google-cloud-speech", "amazon-bedrock-runtime",
    "@azure/openai", "@azure-rest/ai-inference", "microsoft-cognitiveservices-speech-sdk",
    "@google-cloud/text-to-speech", "@google-cloud/speech", "@aws-sdk/client-bedrock-runtime",
    "@aws-sdk/client-polly", "@ai-sdk/azure", "@ai-sdk/amazon-bedrock", "@ai-sdk/mistral",
    "@ai-sdk/groq", "@ai-sdk/cohere", "@ai-sdk/deepseek", "@ai-sdk/xai",
    "@openrouter/ai-sdk-provider", "@mistralai/mistralai-azure", "deepseek", "openrouter",
}

DENIED_HOSTS = re.compile(
    r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com"
    r"|aiplatform\.googleapis\.com|api\.cohere\.(ai|com)|api\.mistral\.ai|api\.groq\.com"
    r"|api\.elevenlabs\.io|api\.replicate\.com|api\.together\.xyz|api-inference\.huggingface\.co"
    r"|api\.fireworks\.ai|api\.deepgram\.com|api\.assemblyai\.com"
    r"|openai\.azure\.com|cognitiveservices\.azure\.com|services\.ai\.azure\.com"
    r"|bedrock-runtime\.[a-z0-9-]+\.amazonaws\.com|polly\.[a-z0-9-]+\.amazonaws\.com"
    r"|texttospeech\.googleapis\.com|speech\.googleapis\.com|openrouter\.ai"
    r"|api\.deepseek\.com|api\.x\.ai|api\.perplexity\.ai|api\.ai21\.com|api\.voyageai\.com"
    r"|api\.stability\.ai|api\.runwayml\.com|api\.play\.ht|api\.lmnt\.com|api\.murf\.ai",
    re.IGNORECASE,
)

LOCKFILES = ["apps/api/uv.lock", "contracts/uv.lock", "services/media/uv.lock", "pnpm-lock.yaml"]
# Every tracked or new text file is scanned, whatever its name: Dockerfiles, shell scripts,
# .jsx, .env.example and docs included. Binary files (a NUL byte early on) are skipped.
MAX_BYTES = 5 * 1024 * 1024
SKIP_PARTS = {"node_modules", ".venv", "dist", ".git", "playwright-report", "test-results"}
# This check and its tests name the hosts on purpose.
SELF = {Path(__file__).resolve(), Path(__file__).resolve().with_name("test_policy_checks.py")}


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


def host_hits(path: Path) -> list[int]:
    """Line numbers in a text file that name a paid AI API host. Binary files: none."""
    data = path.read_bytes()[:MAX_BYTES]
    if b"\0" in data[:8192]:
        return []
    lines = data.decode("utf-8", errors="ignore").splitlines()
    return [number for number, line in enumerate(lines, 1) if DENIED_HOSTS.search(line)]


def main() -> int:
    problems: list[str] = []
    for lockfile in LOCKFILES:
        path = ROOT / lockfile
        if path.exists():
            for name in sorted(locked_names(path) & {p.lower() for p in DENIED_PACKAGES}):
                problems.append(f"{lockfile}: paid AI SDK '{name}'")
    for path in tracked_files():
        if path.resolve() in SELF or SKIP_PARTS & set(path.parts) or not path.is_file():
            continue
        for number in host_hits(path):
            problems.append(f"{path.relative_to(ROOT)}:{number}: paid AI API host")
    if problems:
        print("No-paid-AI check FAILED (CLAUDE.md Rule 1):")
        print("\n".join(f"  {p}" for p in problems))
        return 1
    print("No-paid-AI check passed: no vendor AI SDKs in lockfiles, no paid AI hosts in source.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
