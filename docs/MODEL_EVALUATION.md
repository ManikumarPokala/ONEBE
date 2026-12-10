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

## Text-to-speech (narration)

| Model | Licence | Commercial use | Restrictions / notes | Status | Licence sources (accessed 2026-12-10) |
| --- | --- | --- | --- | --- | --- |
| `hexgrad/Kokoro-82M` + `kokoro` + `misaki` | Apache-2.0 (code and weights) | Yes | **PO:** training data includes synthetic audio from closed commercial TTS providers and CC BY datasets (Koniwa CC BY 3.0, SIWIS CC BY 4.0), so attribution goes in THIRD_PARTY_LICENSES. English G2P extra `misaki[en]` pulls in GPL-3.0 code (`phonemizer-fork`, `espeakng-loader`), which runs in-process in the internal media worker, as allowed by the licence policy for non-distributed components. Stale upstream: pin versions. | candidate, **primary** (pending PO acknowledgement, B-007) | https://huggingface.co/hexgrad/Kokoro-82M · https://github.com/hexgrad/kokoro · https://github.com/hexgrad/misaki |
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
None yet. The Phase 3 bake-off on an L4 will record: schema-valid rate, human rubric score for lessons and quizzes, unverified-claim rate, tokens/s, GPU-seconds per course and cold-start time. Kokoro's real-time factor on Cloud Run CPU will be recorded in Phase 5. Blocked on GCP access (B-003).
