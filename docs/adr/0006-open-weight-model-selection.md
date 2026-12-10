# ADR 0006: Open-weight model candidates (LLM and TTS)

- Status: **Proposed**. It becomes Accepted when (1) the L4 smoke test and quality bake-off in Phase 3 pass (needs GCP access, B-003), and (2) the PO acknowledges the TTS training-data provenance note below (decision rights: "any model with an unclear licence").
- Date: 2026-12-10
- Workstream: ws:ai (TTS part with ws:media)
- Licence evidence: [docs/MODEL_EVALUATION.md](../MODEL_EVALUATION.md)

## Why a model at all (Rule 1)
ONEBE renders everything it can from code: diagrams, schematic maps, charts, motion graphics, slides, PDFs, subtitles, video assembly and validation (ADR 0007). Two jobs cannot be done by ordinary code:

1. **Writing lesson text, assessments and scripts.** This means original explanations, examples, drills, scenarios, quiz items with explanations, and narration scripts, tailored to seven free-text inputs. Templates and rules cannot produce varied, correct instructional prose for open-ended topics. → **one open-weight language model.**
2. **Narration audio.** Rule-based and formant synthesisers (for example espeak-ng on its own) sound robotic and would lower quality, which Rule 5 forbids. → **one open-weight text-to-speech model.**

No image-generation model is proposed. PRD §6 allows one "only where code cannot do it", and no v1 output currently needs it (E13-S05).

## Constraints
- Self-hosted only, no paid APIs, licence allows commercial use.
- LLM: serves on vLLM on one NVIDIA L4 with 24 GB (ADR 0005), so weights of about 17 GB or less leave room for the KV cache. It must support JSON-schema-constrained output and handle English well.
- TTS: English, CPU-friendly (no GPU cost), and **supports pronunciation overrides** so each game pack's lexicon can be applied (PRD §6).

## LLM options (details and sources in MODEL_EVALUATION.md)

| Candidate | Licence | Fits L4? | Notes |
| --- | --- | --- | --- |
| **`google/gemma-4-12B-it-qat-w4a16-ct`** | Apache-2.0 (Gemma 4 is outside the Gemma Terms of Use) | Yes: 10.3 GB vendor-published QAT 4-bit | Released mid-2026, 256K context, built for vLLM. The vLLM recipe does not list L4/Ada, so a smoke test is needed. |
| **`Qwen/Qwen3-14B-AWQ`** | Apache-2.0 | Yes: 10.0 GB vendor-published AWQ | Mature on vLLM (≥0.8.5). AWQ W4A16 is a long-established vLLM path, and our judgement is that it is lower risk on Ada than the newer formats (not benchmarked by us). Thinking mode can be disabled for clean JSON. |
| `google/gemma-4-26B-A4B-it` (community 4-bit) | Apache-2.0 | Tight: 17.2 GB | MoE (3.8B active), likely fast on the L4. Only community quants exist. Bake-off candidate. |
| `Qwen/Qwen3.8-27B` via `RedHatAI/Qwen3.8-27B-INT4` | Apache-2.0 | Very tight: 19.5 GB | Probably the best quality, but little KV headroom and slow dense decoding. Bake-off candidate. |
| `openai/gpt-oss-20b` | Apache-2.0 plus a short usage policy | Memory yes (13.8 GB) | MXFP4 kernels on Ada are not yet confirmed by vLLM. Needs the Harmony format. |
| Llama 3.x / 4 | Llama Community Licence | 8B yes / Scout no | Rejected: attribution, naming and acceptable-use conditions for no quality gain |
| Gemma 3 | Gemma Terms of Use | — | Rejected: Google may restrict use remotely. Superseded by Gemma 4 (Apache-2.0). |
| Mistral Small 3.2 | Apache-2.0 | Community quants only | Reserve only (no vendor 4-bit checkpoint) |
| Mistral Small 4, Phi-4 | Apache-2.0 / MIT | No (119B MoE) / community quants only | Rejected: too large for an L4 / 16K context and no vendor 4-bit |

## TTS options

| Candidate | Licence | CPU | Pronunciation control | Notes |
| --- | --- | --- | --- | --- |
| **Kokoro-82M** (`hexgrad/Kokoro-82M`, `kokoro` + `misaki`) | Apache-2.0 (code and weights). Its English G2P extra pulls in GPL code: `misaki[en]` depends on `phonemizer-fork` (GPLv3+) and `espeakng-loader` (bundles libespeak-ng, GPL-3.0), loaded in-process (PyPI metadata, 2026-12-10). | Yes | **Yes**: inline `[term](/IPA/)` override | Stale (last release 2025-04). Training data includes synthetic audio from closed commercial TTS providers (model card). |
| **Piper** (`OHF-Voice/piper1-gpl`) with `en_US-ljspeech-high` (public domain voice) | Engine GPL-3.0. Voice per-voice. | Yes | **Yes**: raw phonemes `[[ … ]]` | Active. Lower naturalness. Never use `en_US-lessac-*` (research-only data). |
| Phonon-31m-en | Apache-2.0 | Yes, fastest | No | Watch list |
| Chatterbox | MIT | Partly | No | Retired by vendor (Aug 2026), mandatory watermark. Rejected. |
| XTTS-v2, F5-TTS, Voxtral TTS | Non-commercial | — | — | Rejected (licence) |
| Parler, Orpheus, Sesame CSM, Qwen3-TTS, Supertonic, Pocket TTS | Various | Various | No | Rejected: no phoneme control (Orpheus also has an unresolved Llama-derivative licence) |

## Decision (proposed)
- **LLM primary: `google/gemma-4-12B-it-qat-w4a16-ct`. Fallback: `Qwen/Qwen3-14B-AWQ`.**
  - Both are Apache-2.0, vendor-quantised, and fit an L4 with room for batching.
  - The final choice is made by a Phase 3 bake-off on an L4, covering:
    - schema-valid output rate
    - a lesson and quiz quality rubric scored by a human
    - unverified-claim rate
    - tokens per second
    - GPU-seconds per course
  - The two larger 4-bit candidates are included only if the primary falls short. Results go in MODEL_EVALUATION.md.
- **TTS primary: Kokoro-82M**, with ONEBE's per-game-pack lexicon applied as inline phoneme overrides.
  - The stock English pipeline is used, so the GPL-3.0 espeak-ng fallback (`phonemizer-fork`, `espeakng-loader`) runs **inside the internal media worker**. This is allowed by the licence policy for internal, never-distributed server components (`docs/THIRD_PARTY_LICENSES.md`).
  - Every word that is in neither our lexicon nor misaki's dictionaries, and so reaches the espeak fallback, is reported as a media QA warning. Gaming terms are then added to the lexicon instead of being guessed silently.
  - Versions are pinned, because upstream is stale. Wheels are mirrored to a **private** package store (Artifact Registry, once GCP exists), **never committed to this repository**. The repo is public (B-002), and committing GPL binaries would be distribution.
  - If ONEBE is ever distributed outside GG Life, or the PO picks an open-source licence for the repo (B-001), this must be reviewed. The option recorded for that case is to call `KModel` with `misaki.en.G2P(fallback=None)`, install without the GPL extras, and add a CI check. Its feasibility is unverified.
- **TTS fallback: Piper** with `en_US-ljspeech-high` (GPL-3.0 engine, run as an unmodified separate process).

## PO decisions needed
1. **Kokoro provenance.** The model card says the training data includes synthetic audio from closed commercial TTS providers. The licence (Apache-2.0) is clear, but provenance carries some risk. The PO should accept this or choose Piper. Logged as B-007.
2. **Cost of a larger GPU.** If neither 12–14B model meets the quality bar on an L4, moving to an RTX PRO 6000 roughly doubles the GPU price. That is a cost increase (hard stop 2).

## Consequences
- Local development uses the `fake` provider (deterministic, contract-valid). Developers with a capable laptop may point at llama.cpp or Ollama running a GGUF of the same model family.
- The model ID (with version, e.g. a Hugging Face revision) is written to `generationMeta.model_id` on every generated artefact from Phase 3. The field is optional in the contract because people can also create items by hand.
