# Model Evaluation and Licence Register

Every model ONEBE uses is recorded here **before adoption**, with its commercial-use licence verified from the official source (CLAUDE.md Rule 1). The decision and the "why code was not enough" reasoning are in [ADR 0006](adr/0006-open-weight-model-selection.md).

- Licences were checked on **2026-12-10** from official model cards, LICENSE files and vendor licence pages. The source URLs are listed for each model.
- This is not legal advice. Anything marked **PO** needs a PO decision before adoption.
- Status values: `candidate` (licence checked, not yet tested), `adopted` (in use, evaluation evidence recorded), `rejected`.

## Language model (lesson text, assessments, scripts)

| Model | Licence | Commercial use | Restrictions | Size on L4 | Status | Licence sources (accessed 2026-12-10) |
| --- | --- | --- | --- | --- | --- | --- |
| `google/gemma-4-12B-it-qat-w4a16-ct` | Apache-2.0. Gemma 4 is explicitly outside the Gemma Terms of Use. | Yes | Apache notice | 10.26 GB (vendor QAT W4A16) | candidate, **primary** | https://huggingface.co/google/gemma-4-12B-it-qat-w4a16-ct · https://gemma.ai/resources/apache-2/ · https://gemma.ai/resources/terms/ |
| `Qwen/Qwen3-14B-AWQ` | Apache-2.0 (LICENSE "Copyright 2024 Alibaba Cloud") | Yes | Apache notice | 9.98 GB (vendor AWQ) | candidate, **fallback** | https://huggingface.co/Qwen/Qwen3-14B/blob/main/LICENSE · https://huggingface.co/Qwen/Qwen3-14B-AWQ |
| `google/gemma-4-26B-A4B-it` (community AWQ 4-bit) | Apache-2.0 (base) | Yes | Community quant: check its own card before use | 17.19 GB | candidate (bake-off only) | https://huggingface.co/google/gemma-4-26B-A4B-it |
| `Qwen/Qwen3.8-27B` via `RedHatAI/Qwen3.8-27B-INT4` | Apache-2.0 | Yes | Third-party quant | 19.45 GB (tight) | candidate (bake-off only) | https://huggingface.co/Qwen/Qwen3.8-27B · https://huggingface.co/RedHatAI/Qwen3.8-27B-INT4 |
| `openai/gpt-oss-20b` | Apache-2.0 + USAGE_POLICY | Yes | Harmony format. Ada MXFP4 kernels not confirmed. | 13.76 GB | candidate (reserve) | https://huggingface.co/openai/gpt-oss-20b · https://huggingface.co/openai/gpt-oss-20b/blob/main/USAGE_POLICY |
| `mistralai/Mistral-Small-3.2-24B-Instruct-2506` | Apache-2.0 | Yes | No vendor 4-bit checkpoint | community quant only | candidate (reserve) | https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506 |
| Meta Llama 3.1 / Llama 4 | Llama Community Licence | Conditional | 700M MAU clause, "Built with Llama", naming rule, acceptable-use policy | — | rejected (licence overhead) | https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct · https://dev.meta.ai/llama/llama4/license/ |
| Google Gemma 3 | Gemma Terms of Use | Conditional | Prohibited-use policy, remote restriction right, pass-through | — | rejected (superseded by Gemma 4) | https://gemma.ai/resources/terms/ |
| `microsoft/phi-4` | MIT | Yes | 16K context, no vendor 4-bit | 29.3 GB bf16 | rejected (capability) | https://huggingface.co/microsoft/phi-4 |

### Local development only (ADR 0015)

Not a production candidate. Used on developer machines through Ollama so the runtime agents and the workflow engine can be exercised against a real model before the GCP L4 exists (B-003). Never configured in staging or production.

| Model | Licence | Commercial use | Restrictions | Local artefact | Status | Licence sources (accessed 2026-12-11) |
| --- | --- | --- | --- | --- | --- | --- |
| `Qwen/Qwen3-8B` | Apache-2.0. Model card metadata `license: apache-2.0`; the repository's LICENSE file is "Apache License, Version 2.0, January 2004", "Copyright 2024 Alibaba Cloud". | Yes | Apache notice | Ollama tag `qwen3:8b`: GGUF, Q4_K_M quantisation, 8.19B parameters, 5.2 GB, digest `500a1f067a9f` (full: `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`). The Ollama library page shows the Apache-2.0 licence for the tag, and the local blob's GGUF metadata says `general.basename: Qwen3`, `general.size_label: 8B`, `general.license: apache-2.0`. It is a quantisation of the official weights, not a fine-tune; Ollama does not publish the conversion recipe, so "unmodified apart from quantisation" rests on the tag's metadata and Ollama's library listing. | adopted (**local development only**) | https://huggingface.co/Qwen/Qwen3-8B · https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE · https://ollama.com/library/qwen3:8b · local `GET /api/show` on Ollama 0.13.5 |

Why a model at all, and why this one locally: ADR 0015 (and ADR 0006 for production). Qwen3-8B is the same family as the production fallback `Qwen/Qwen3-14B-AWQ`, it was already on the development machine, and the free disk (about 6 GB) leaves no room for another model. Thinking mode is switched off for JSON output (`think: false` in Ollama, `enable_thinking: false` in vLLM, per the model card).

## Text-to-speech (narration)

| Model | Licence | Commercial use | Restrictions / notes | Status | Licence sources (accessed 2026-12-10) |
| --- | --- | --- | --- | --- | --- |
| `hexgrad/Kokoro-82M` (ONNX export via `onnxruntime` + `espeak-ng` subprocess G2P) | Apache-2.0 (weights); MIT (`onnxruntime`) | Yes | **PO approved 2026-12-12 (`B-007` resolved):** training data includes synthetic audio from closed commercial TTS providers and CC BY datasets (Koniwa CC BY 3.0, SIWIS CC BY 4.0); attributions recorded in `docs/THIRD_PARTY_LICENSES.md`. Runs via `onnxruntime` + `numpy` with `espeak-ng` invoked strictly as a subprocess (no GPL Python packages in `uv.lock`). Weights (`kokoro-v1.0.onnx` / `voices-v1.0.bin`) stay outside git (`ONEBE_TTS_MODEL_DIR`). | **adopted (primary)** | https://huggingface.co/hexgrad/Kokoro-82M · https://github.com/thewh1teagle/kokoro-onnx · https://github.com/hexgrad/kokoro |
| Piper (`OHF-Voice/piper1-gpl`) + voice `en_US-ljspeech-high` | Engine GPL-3.0. Voice public domain (from scratch). | Yes (engine run as a separate process; voice cleared) | Never `en_US-lessac-*` or lessac-derived voices (Lessac data is research-only). Check each downloaded MODEL_CARD. | candidate, **fallback** | https://github.com/OHF-Voice/piper1-gpl · https://raw.githubusercontent.com/OHF-Voice/piper1-gpl/main/docs/COMMERCIAL_USE.md · https://www.cstr.ed.ac.uk/projects/blizzard/2013/lessac_blizzard2013/license.html |
| `gradium/phonon-31m-en` | Apache-2.0 (31m-en only; 40M variants are CC BY-NC) | Yes | No pronunciation control | watch list | https://huggingface.co/gradium/phonon-31m-en |
| `ResembleAI/chatterbox` | MIT | Yes | Retired by vendor Aug 2026. Mandatory watermark. No phoneme control. | rejected | https://github.com/resemble-ai/chatterbox |
| `coqui/XTTS-v2` | Coqui Public Model Licence | **No** | Non-commercial | rejected | https://huggingface.co/coqui/XTTS-v2/blob/main/LICENSE.txt |
| `SWivid/F5-TTS` | Code MIT, weights CC-BY-NC | **No** | — | rejected | https://github.com/SWivid/F5-TTS |
| `mistralai/Voxtral-4B-TTS-2603` | CC-BY-NC-4.0 | **No** | — | rejected | HF API metadata |
| `canopylabs/orpheus-3b-0.1-ft` | Tag Apache-2.0 on a Llama 3.2 base | Unclear | Llama pass-through unresolved | rejected | https://huggingface.co/canopylabs/orpheus-3b-0.1-ft |
| Parler-TTS mini, Sesame CSM, Qwen3-TTS, Supertonic 3, Pocket TTS, Kitten TTS | Various (Apache-2.0, OpenRAIL-M, CC BY) | Various | No phoneme or lexicon control (hard requirement) | rejected | Model cards on huggingface.co |

## Image generation
None proposed. Code renders all v1 visuals (ADR 0007). Any future model needs an ADR and an entry here first.

## Evaluation results
**Local smoke test (not the bake-off).** 2026-12-11, Ollama 0.13.5, `qwen3:8b` Q4_K_M, Apple M4 16 GB, `apps/api/tests/test_llm_local_model.py`: one quiz item against a draft 2020-12 schema. It was schema-valid on the first attempt in 4 of 4 runs by the author: 66 tokens in each time, 123, 128, 128 and 127 tokens out, and 14.53, 7.49, 8.00 and 8.14 s wall. The first run probably included a model reload, and the fourth ran after the PR #42 round 1 review fixes. The independent reviewer's run was also valid on the first attempt: 66 in, 132 out, 7.28 s. Each run is listed in ADR 0015. This is a local measurement for progress evidence only (ADR 0015, B-010).

**Bake-off:** none yet. The Phase 3 bake-off on an L4 will record: schema-valid rate, human rubric score for lessons and quizzes, unverified-claim rate, tokens/s, GPU-seconds per course and cold-start time. Kokoro's real-time factor on Cloud Run CPU will be recorded in Phase 5. Blocked on GCP access (B-003).
