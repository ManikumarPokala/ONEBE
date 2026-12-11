"""Phase 5 MediaProductionAgent (9th logical role, E06-S03, E11-S01-S08).

Produces schema-valid storyboard scenes for lessons using the shared process ``ModelClient``
while guaranteeing Guardrail 3 (zero real map/location names in tactical_map schematics) and
zero presenter/avatar scenes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from onebe_api.engine import (
    AgentContext,
    AgentOutput,
    AgentRole,
    PermanentAgentError,
    StepTelemetry,
)
from onebe_api.game_packs import GamePack, GamePackRegistry
from onebe_api.llm import ModelClient, ModelConfigurationError, ModelError, ModelSchemaError
from onebe_api.models import new_id


def _iso_utc() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_short(text: str, max_len: int, fallback: str) -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return fallback
    return cleaned[:max_len].strip() or fallback


def _pick_narration_term(pack: GamePack) -> str:
    """Pick a pronunciation-lexicon term for narration without leaking into tactical maps."""
    for term in pack.pronunciation_lexicon:
        if term.lower() not in pack.forbidden_map_terms():
            return term
    return next(iter(pack.pronunciation_lexicon), pack.name)


_MEDIA_SCENE_LLM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["purpose", "narration", "visual"],
    "properties": {
        "purpose": {"type": "string", "minLength": 1, "maxLength": 200},
        "narration": {
            "type": "object",
            "additionalProperties": False,
            "required": ["segments"],
            "properties": {
                "segments": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["id", "text", "pause_after_ms"],
                        "properties": {
                            "id": {"type": "string", "pattern": "^n[0-9]{1,3}$"},
                            "text": {"type": "string", "minLength": 1, "maxLength": 380},
                            "pause_after_ms": {"type": "integer", "minimum": 0, "maximum": 3000},
                        },
                    },
                }
            },
        },
        "visual": {"type": "object"},
    },
}


class MediaProductionAgent:
    """9th logical agent role: storyboard generation & single-scene regeneration (E06-S03)."""

    name = "media_production"
    role = AgentRole.MEDIA_PRODUCTION
    output_schema = "storyboard-scene.schema.json"

    def __init__(self, model: ModelClient, game_packs: GamePackRegistry) -> None:
        self._model = model
        self._packs = game_packs

    def _call_scene_model(
        self,
        *,
        lesson_doc: Mapping[str, Any],
        pack: GamePack,
        visual_kind: str,
        order: int,
        instructions: str | None = None,
        existing_scene: Mapping[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, StepTelemetry]:
        prompt_payload = {
            "game": pack.id,
            "game_name": pack.name,
            "lesson_title": lesson_doc.get("title", "Lesson"),
            "visual_kind": visual_kind,
            "order": order,
            "instructions": instructions,
            "existing_scene": existing_scene,
            "lexicon_sample": _pick_narration_term(pack),
        }
        try:
            res = self._model.generate_json(
                schema_name="media_scene",
                schema=_MEDIA_SCENE_LLM_SCHEMA,
                system=(
                    "Generate one ONEBE storyboard scene update without using any real game map "
                    "or location names inside tactical_map visuals, and never use avatars."
                ),
                user=(
                    "Produce JSON for:\n```json\n"
                    + json.dumps(prompt_payload, ensure_ascii=False)
                    + "\n```"
                ),
                max_tokens=1500,
                temperature=0.2,
            )
            telemetry = StepTelemetry(
                tokens_in=res.tokens_in,
                tokens_out=res.tokens_out,
                gpu_seconds=res.gpu_seconds,
                wall_seconds=res.wall_seconds,
            )
            doc = res.document if isinstance(res.document, dict) else None
            return doc, telemetry
        except (ModelConfigurationError, ModelSchemaError) as exc:
            raise PermanentAgentError(str(exc)) from exc
        except ModelError as exc:
            if not exc.retryable:
                raise PermanentAgentError(str(exc)) from exc
            raise

    def build_lesson_storyboard(
        self,
        *,
        lesson_doc: Mapping[str, Any],
        pack: GamePack,
        course_title: str,
        run_id: str,
    ) -> list[dict[str, Any]]:
        """Build 4 deterministic, contract-valid storyboard scenes for a lesson."""
        lesson_id = str(lesson_doc["id"])
        lesson_title = _safe_short(str(lesson_doc.get("title", "Lesson focus")), 96, "Lesson")
        lex_term = _pick_narration_term(pack)
        explanation = str(lesson_doc.get("explanation", "Execute deliberate fundamentals."))
        first_sentence = _safe_short(re.split(r"(?<=[.!?])\s+", explanation)[0], 260, lesson_title)
        drills = lesson_doc.get("drills") or []
        drill_title = _safe_short(
            str(drills[0].get("title", "Execution sequence")) if drills else "Execution sequence",
            72,
            "Execution sequence",
        )
        ts = _iso_utc()

        scenes: list[dict[str, Any]] = [
            {
                "id": new_id("scn"),
                "lesson_id": lesson_id,
                "order": 1,
                "purpose": _safe_short(f"Introduce {lesson_title}", 160, "Intro title card"),
                "template_version": "0.1.0",
                "target_seconds": 4.0,
                "narration": {
                    "segments": [
                        {
                            "id": "n1",
                            "text": _safe_short(
                                f"In this lesson on {lesson_title}, apply disciplined {lex_term} "
                                "fundamentals from start to finish.",
                                360,
                                lesson_title,
                            ),
                            "pause_after_ms": 250,
                        }
                    ]
                },
                "visual": {
                    "kind": "title_card",
                    "title": lesson_title,
                    "subtitle": _safe_short(f"{pack.name} — {course_title}", 150, pack.name),
                },
                "beats": [
                    {"at_segment": "n1", "element_id": "title", "action": "appear", "offset_ms": 0}
                ],
                "meta": {"run_id": run_id, "version": 1, "generated_at": ts},
            },
            {
                "id": new_id("scn"),
                "lesson_id": lesson_id,
                "order": 2,
                "purpose": "Show safe rotation path using an original generic schematic.",
                "template_version": "0.1.0",
                "target_seconds": 5.0,
                "narration": {
                    "segments": [
                        {
                            "id": "n1",
                            "text": (
                                "Move from hard cover along the high-ground flank before locking "
                                "your objective crossfire."
                            ),
                            "pause_after_ms": 250,
                        },
                        {
                            "id": "n2",
                            "text": "Keep a fallback route open if defenders contest early.",
                            "pause_after_ms": 250,
                        },
                    ]
                },
                "visual": {
                    "kind": "tactical_map",
                    "title": "Schematic: ridge flank and cover entry",
                    "zones": [
                        {
                            "id": "zone_cover",
                            "label": "Hard Cover",
                            "polygon": [[0.14, 0.56], [0.34, 0.56], [0.34, 0.78], [0.14, 0.78]],
                            "style": "cover",
                        },
                        {
                            "id": "zone_obj",
                            "label": "Objective Sector",
                            "polygon": [[0.66, 0.22], [0.88, 0.22], [0.88, 0.48], [0.66, 0.48]],
                            "style": "objective",
                        },
                    ],
                    "markers": [
                        {"id": "ally_entry", "at": [0.22, 0.66], "role": "ally", "label": "Entry"},
                        {
                            "id": "obj_anchor",
                            "at": [0.76, 0.35],
                            "role": "objective",
                            "label": "Anchor",
                        },
                    ],
                    "paths": [
                        {
                            "id": "route_main",
                            "points": [[0.22, 0.66], [0.48, 0.42], [0.76, 0.35]],
                            "style": "movement",
                            "label": "Primary flank",
                        },
                        {
                            "id": "route_fallback",
                            "points": [[0.22, 0.66], [0.30, 0.84]],
                            "style": "retreat",
                            "label": "Fallback",
                        },
                    ],
                },
                "beats": [
                    {"at_segment": "n1", "element_id": "route_main", "action": "draw"},
                    {
                        "at_segment": "n2",
                        "element_id": "route_fallback",
                        "action": "draw",
                        "offset_ms": 200,
                    },
                ],
                "meta": {"run_id": run_id, "version": 1, "generated_at": ts},
            },
            {
                "id": new_id("scn"),
                "lesson_id": lesson_id,
                "order": 3,
                "purpose": "Break tactical execution into repeatable four-step sequence.",
                "template_version": "0.1.0",
                "target_seconds": 5.0,
                "narration": {
                    "segments": [
                        {
                            "id": "n1",
                            "text": _safe_short(
                                f"Follow the {drill_title} sequence: scan lanes, anchor cover, "
                                "commit utility, and trade cleanly.",
                                360,
                                "Scan, anchor, commit utility, and trade cleanly.",
                            ),
                            "pause_after_ms": 250,
                        }
                    ]
                },
                "visual": {
                    "kind": "diagram",
                    "title": drill_title,
                    "layout": "flow_lr",
                    "nodes": [
                        {"id": "step_1", "label": "Scan angle"},
                        {"id": "step_2", "label": "Anchor cover"},
                        {"id": "step_3", "label": "Commit utility"},
                        {"id": "step_4", "label": "Trade cleanly"},
                    ],
                    "edges": [
                        {"id": "e1", "from": "step_1", "to": "step_2", "label": "info"},
                        {"id": "e2", "from": "step_2", "to": "step_3", "label": "timing"},
                        {"id": "e3", "from": "step_3", "to": "step_4", "label": "sync"},
                    ],
                },
                "beats": [
                    {"at_segment": "n1", "element_id": "step_1", "action": "appear"},
                    {
                        "at_segment": "n1",
                        "element_id": "e1",
                        "action": "draw",
                        "offset_ms": 300,
                    },
                ],
                "meta": {"run_id": run_id, "version": 1, "generated_at": ts},
            },
            {
                "id": new_id("scn"),
                "lesson_id": lesson_id,
                "order": 4,
                "purpose": "Reinforce the core habit learners should retain after practice.",
                "template_version": "0.1.0",
                "target_seconds": 4.0,
                "narration": {
                    "segments": [
                        {
                            "id": "n1",
                            "text": first_sentence,
                            "pause_after_ms": 300,
                        }
                    ]
                },
                "visual": {
                    "kind": "callout",
                    "tone": "tip",
                    "text": _safe_short(first_sentence, 190, "Review every decision calmly."),
                },
                "beats": [{"at_segment": "n1", "element_id": "callout", "action": "appear"}],
                "meta": {"run_id": run_id, "version": 1, "generated_at": ts},
            },
        ]
        return scenes

    def regenerate_single_scene(
        self,
        existing_scene: Mapping[str, Any],
        *,
        lesson_doc: Mapping[str, Any],
        pack: GamePack,
        run_id: str,
        instructions: str | None = None,
    ) -> tuple[dict[str, Any], StepTelemetry]:
        """Regenerate one scene via shared ``ModelClient`` without altering sibling scenes."""
        updated = deepcopy(dict(existing_scene))
        visual = updated.get("visual") or {}
        kind = str(visual.get("kind", "callout"))
        order = int(updated.get("order", 1))
        llm_data, telemetry = self._call_scene_model(
            lesson_doc=lesson_doc,
            pack=pack,
            visual_kind=kind,
            order=order,
            instructions=instructions,
            existing_scene=existing_scene,
        )

        if llm_data is not None:
            if isinstance(llm_data.get("purpose"), str) and llm_data["purpose"].strip():
                updated["purpose"] = _safe_short(llm_data["purpose"], 200, "Refined scene")
            narration = llm_data.get("narration")
            if isinstance(narration, dict) and isinstance(narration.get("segments"), list):
                non_blank = [
                    seg
                    for seg in narration["segments"][:4]
                    if isinstance(seg, dict) and str(seg.get("text", "")).strip()
                ]
                valid_segs = [
                    {
                        "id": f"n{idx + 1}",
                        "text": _safe_short(str(seg.get("text", "")), 380, "Hold discipline."),
                        "pause_after_ms": max(0, min(3000, int(seg.get("pause_after_ms", 250)))),
                    }
                    for idx, seg in enumerate(non_blank)
                ]
                if valid_segs:
                    updated["narration"] = {"segments": valid_segs}
        elif instructions and instructions.strip():
            segs = list(updated.get("narration", {}).get("segments", []))
            if segs:
                segs[0] = {
                    **segs[0],
                    "text": _safe_short(
                        f"{segs[0].get('text', '')} ({instructions})",
                        380,
                        str(segs[0].get("text", "Updated scene")),
                    ),
                }
                updated["narration"] = {"segments": segs}

        seg_ids = {
            str(seg["id"])
            for seg in updated.get("narration", {}).get("segments", [])
            if isinstance(seg, dict) and isinstance(seg.get("id"), str)
        }
        if isinstance(updated.get("beats"), list):
            updated["beats"] = [
                beat
                for beat in updated["beats"]
                if isinstance(beat, dict) and str(beat.get("at_segment")) in seg_ids
            ]

        clean_note = instructions.strip() if isinstance(instructions, str) else ""
        base_vis = (
            dict(updated.get("visual") or {}) if isinstance(updated.get("visual"), dict) else {}
        )
        if clean_note and kind == "callout":
            updated["visual"] = {
                **base_vis,
                "text": _safe_short(clean_note, 190, str(base_vis.get("text", "Key tip"))),
            }
        elif clean_note and kind == "title_card":
            updated["visual"] = {
                **base_vis,
                "subtitle": _safe_short(
                    clean_note, 150, str(base_vis.get("subtitle") or "Overview")
                ),
            }

        raw_meta = updated.get("meta")
        prev_meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
        next_ver = int(prev_meta.get("version", 1)) + 1
        updated["meta"] = {
            "run_id": run_id,
            "version": next_ver,
            "generated_at": _iso_utc(),
        }
        return updated, telemetry

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        """Execute a workflow step targeting a single storyboard scene."""
        brief = inputs.get("orchestrator") or {}
        game_id = str(brief.get("game") or context.params.get("game") or "")
        pack = self._packs.get(game_id, include_disabled=True)
        if pack is None:
            raise PermanentAgentError(f"Game pack {game_id!r} not found")
        lesson_doc = context.params.get("lesson_doc") or {}
        existing = context.params.get("existing_scene")
        if not isinstance(existing, Mapping):
            course_title = str(context.params.get("course_title") or "Course")
            generated = self.build_lesson_storyboard(
                lesson_doc=lesson_doc,
                pack=pack,
                course_title=course_title,
                run_id=context.run_id,
            )
            return AgentOutput(doc=generated[0])
        updated, telemetry = self.regenerate_single_scene(
            existing,
            lesson_doc=lesson_doc,
            pack=pack,
            run_id=context.run_id,
            instructions=context.instructions,
        )
        return AgentOutput(doc=updated, telemetry=telemetry)
