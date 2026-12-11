"""Tests for the CI policy checks. Standard library only:

    python3 -m unittest discover -s scripts -p "test_*.py"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_licences  # noqa: E402
import check_no_paid_ai  # noqa: E402


class LicenceExpressions(unittest.TestCase):
    ALLOWED = [
        "MIT",
        "MIT OR Apache-2.0",
        "(MIT OR GPL-3.0)",
        "(MIT) OR (GPL-3.0)",
        "(MIT AND Zlib)",
        "((MIT))",
        "Apache-2.0 WITH LLVM-exception",
        "BSD-3-Clause; MIT",
        "Apache Software License; BSD License",
        "PSFL; Python Software Foundation License",
        "BlueOak-1.0.0",
        "MPL-2.0",
        "OFL-1.1",
        "SIL Open Font License 1.1",
    ]
    REFUSED = [
        "MIT AND CC-BY-SA-4.0",
        "Apache-2.0 AND Commercial",
        "GPL-3.0 OR Proprietary",
        "GPL-2.0 WITH Classpath-exception-2.0",
        "MIT; GPL-2.0",
        "(BSD-2-Clause OR MIT) AND CC-BY-NC-4.0",
        "(GPL-3.0) AND (MIT)",
        "Apache-2.0 WITH Commons-Clause",
        "MIT WITH Some-Custom-Exception",
        "Custom MIT-style, commercial use requires paid licence",
        "MIT, CC-BY-SA-4.0",
        "MIT / CC-BY-SA-4.0",
        "BSD-like",
        "(MIT",
        "UNKNOWN",
        "",
    ]

    def test_allowed(self) -> None:
        for licence in self.ALLOWED:
            with self.subTest(licence=licence):
                self.assertIsNone(check_licences.verdict("npm", "pkg", licence))

    def test_refused(self) -> None:
        for licence in self.REFUSED:
            with self.subTest(licence=licence):
                self.assertIsNotNone(check_licences.verdict("npm", "pkg", licence))

    def test_full_licence_text_is_judged_by_its_title(self) -> None:
        text = "Apache License\n   Version 2.0\n\nTERMS AND CONDITIONS FOR USE, REPRODUCTION"
        self.assertIsNone(check_licences.verdict("python", "pkg", text))
        text = "GNU GENERAL PUBLIC LICENSE\n   Version 3\n\nMIT-style notice below"
        self.assertIsNotNone(check_licences.verdict("python", "pkg", text))

    def test_exceptions_need_the_exact_licence(self) -> None:
        self.assertIsNone(check_licences.verdict("python", "psycopg", "LGPL-3.0-only"))
        self.assertIsNotNone(check_licences.verdict("python", "psycopg", "GPL-3.0-only"))

    def test_multiline_exception_matches_its_title_line_only(self) -> None:
        title = "BSD License; Copyright (c) 2001-2002 Enthought, Inc. 2003, SciPy Developers."
        version = check_licences.EXCEPTIONS[("python", "scipy")].version
        self.assertIsNone(
            check_licences.verdict("python", "scipy", f"{title}\n All rights", version)
        )
        self.assertIsNotNone(
            check_licences.verdict("python", "scipy", "GPL-3.0\n" + title, version)
        )

    def test_free_text_exceptions_are_pinned_to_the_reviewed_version(self) -> None:
        for name in ("pyglet", "reportlab", "scipy", "pypdfium2"):
            exception = check_licences.EXCEPTIONS[("python", name)]
            with self.subTest(package=name):
                self.assertIsNotNone(exception.version)
                self.assertIsNone(
                    check_licences.verdict("python", name, exception.licence, exception.version)
                )
                # An upgrade (or an unknown version) fails until someone re-reviews it.
                self.assertIn(
                    "re-check",
                    check_licences.verdict("python", name, exception.licence, "999.0") or "",
                )
                self.assertIsNotNone(check_licences.verdict("python", name, exception.licence))

    def test_spdx_exceptions_are_not_version_pinned(self) -> None:
        self.assertIsNone(check_licences.verdict("python", "psycopg", "LGPL-3.0-only", "9.9.9"))
        self.assertIsNone(check_licences.verdict("npm", "caniuse-lite", "CC-BY-4.0", "1.0.1"))
        self.assertIsNotNone(check_licences.verdict("npm", "caniuse-lite", "CC-BY-SA-4.0", "1"))


class PaidAiHosts(unittest.TestCase):
    def test_hosts_are_found_in_any_text_file(self) -> None:
        samples = {
            "Dockerfile": "ENV URL=https://api.openai.com/v1\n",
            "run.sh": "curl https://myco.openai.azure.com/openai/deployments\n",
            "App.jsx": "fetch('https://openrouter.ai/api/v1/chat')\n",
            ".env.example": "TTS=https://texttospeech.googleapis.com/v1\n",
            "notes.md": "uses bedrock-runtime.us-east-1.amazonaws.com\n",
            "config.txt": "endpoint: API.ANTHROPIC.COM\n",
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, text in samples.items():
                path = Path(folder) / name
                path.write_text("first line\n" + text, encoding="utf-8")
                with self.subTest(file=name):
                    self.assertEqual(check_no_paid_ai.host_hits(path), [2])

    def test_binary_and_clean_files_pass(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "image.png"
            binary.write_bytes(b"\x89PNG\0\0api.openai.com")
            clean = Path(folder) / "main.py"
            clean.write_text("BASE = 'http://vllm:8000/v1'\n", encoding="utf-8")
            self.assertEqual(check_no_paid_ai.host_hits(binary), [])
            self.assertEqual(check_no_paid_ai.host_hits(clean), [])

    def test_vendor_sdks_are_denied(self) -> None:
        for name in ("openai", "@azure/openai", "@aws-sdk/client-bedrock-runtime", "litellm"):
            with self.subTest(package=name):
                self.assertIn(name, check_no_paid_ai.DENIED_PACKAGES)


if __name__ == "__main__":
    unittest.main()
