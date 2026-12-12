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
    """Shorten text cleanly on word boundaries without mid-word truncation."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return fallback
    if len(cleaned) <= max_len:
        return cleaned
    window = cleaned[: max_len + 1]
    if " " in window:
        trimmed = window.rsplit(" ", 1)[0].rstrip(",;:-")
        if trimmed:
            return trimmed
    return cleaned[:max_len].strip() or fallback


_ABBREV_DOT_RE = re.compile(r"\b(?:v\d+(?:\.\d+)*|e\.g|i\.e|vs|Dr|Mr|Mrs|Ms|St|No|Fig)\.", re.I)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")


def split_into_sentences(text: str) -> list[str]:
    """Split prose into ordered sentences without breaking version numbers or abbreviations."""
    clean = " ".join(text.split()).strip()
    if not clean:
        return []
    # Protect decimal / version dots (e.g. v4.7.0, 1.5s) and common abbreviations.
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", clean)
    protected = _ABBREV_DOT_RE.sub(lambda m: m.group(0).replace(".", "<DOT>"), protected)
    raw = _SENTENCE_SPLIT_RE.split(protected)
    return [part.replace("<DOT>", ".").strip() for part in raw if part.strip()]


def _chunk_long_sentence(sentence: str, max_len: int = 360) -> list[str]:
    """Split an overlong sentence cleanly on clause or word boundaries <= max_len."""
    clean = " ".join(sentence.split()).strip()
    if len(clean) <= max_len:
        return [clean] if clean else []
    clauses = re.split(r"(?<=[;:,—\u2013])\s+", clean)
    out: list[str] = []
    buf = ""
    for clause in clauses:
        candidate = clause if not buf else f"{buf} {clause}"
        if len(candidate) <= max_len:
            buf = candidate
            continue
        if buf:
            out.append(buf)
            buf = ""
        if len(clause) <= max_len:
            buf = clause
        else:
            for word in clause.split():
                cand_w = word if not buf else f"{buf} {word}"
                if len(cand_w) <= max_len:
                    buf = cand_w
                else:
                    if buf:
                        out.append(buf)
                    buf = word[:max_len]
    if buf:
        out.append(buf)
    return out


def _paragraphs_to_segments(
    paragraphs: list[str],
    *,
    sentence_pause_ms: int = 240,
    paragraph_pause_ms: int = 440,
    max_chars: int = 360,
) -> list[dict[str, Any]]:
    """Convert ordered paragraphs into schema-valid narration segments preserving order & pauses."""
    raw_items: list[tuple[str, int]] = []
    for raw_para in paragraphs:
        for sub_para in re.split(r"\n\s*\n", str(raw_para or "")):
            sentences = split_into_sentences(sub_para)
            for s_idx, sent in enumerate(sentences):
                chunks = _chunk_long_sentence(sent, max_len=max_chars)
                is_last_in_para = s_idx == len(sentences) - 1
                for c_idx, chunk in enumerate(chunks):
                    is_last_chunk = c_idx == len(chunks) - 1
                    pause = (
                        paragraph_pause_ms
                        if (is_last_in_para and is_last_chunk)
                        else (sentence_pause_ms if is_last_chunk else 120)
                    )
                    raw_items.append((chunk, pause))
    return [
        {"id": f"n{idx + 1}", "text": text, "pause_after_ms": pause}
        for idx, (text, pause) in enumerate(raw_items)
    ]


def _estimate_target_seconds(segments: list[dict[str, Any]]) -> float:
    words = sum(len(str(seg.get("text", "")).split()) for seg in segments)
    pauses = sum(int(seg.get("pause_after_ms", 240)) for seg in segments) / 1000.0
    est = words / 2.5 + pauses + 0.5
    return round(max(4.0, min(90.0, est)), 1)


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
                    "maxItems": 40,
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
        """Build complete, ordered, contract-valid storyboard scenes covering the full lesson."""
        lesson_id = str(lesson_doc["id"])
        lesson_title = _safe_short(str(lesson_doc.get("title", "Lesson focus")), 96, "Lesson")
        lex_term = _pick_narration_term(pack)
        explanation = str(lesson_doc.get("explanation") or "").strip()
        examples = [e for e in (lesson_doc.get("examples") or []) if isinstance(e, Mapping)]
        breakdowns = [
            b for b in (lesson_doc.get("tactical_breakdowns") or []) if isinstance(b, Mapping)
        ]
        drills = [d for d in (lesson_doc.get("drills") or []) if isinstance(d, Mapping)]
        routines = [
            r for r in (lesson_doc.get("training_routines") or []) if isinstance(r, Mapping)
        ]
        scenarios = [s for s in (lesson_doc.get("scenarios") or []) if isinstance(s, Mapping)]
        ts = _iso_utc()

        scenes: list[dict[str, Any]] = []
        order_counter = 1

        def _append_scene(
            *,
            purpose: str,
            segments: list[dict[str, Any]],
            visual: dict[str, Any],
            beats: list[dict[str, Any]],
        ) -> None:
            nonlocal order_counter
            if not segments:
                return
            # Respect schema max 40 segments per scene by spilling long sections cleanly.
            for chunk_start in range(0, len(segments), 36):
                batch = segments[chunk_start : chunk_start + 36]
                reindexed = [
                    {
                        "id": f"n{i + 1}",
                        "text": seg["text"],
                        "pause_after_ms": seg["pause_after_ms"],
                    }
                    for i, seg in enumerate(batch)
                ]
                valid_seg_ids = {seg["id"] for seg in reindexed}
                batch_beats = (
                    [b for b in beats if b["at_segment"] in valid_seg_ids]
                    if chunk_start == 0
                    else []
                )
                scenes.append(
                    {
                        "id": new_id("scn"),
                        "lesson_id": lesson_id,
                        "order": order_counter,
                        "purpose": _safe_short(purpose, 180, lesson_title),
                        "template_version": "0.1.0",
                        "target_seconds": _estimate_target_seconds(reindexed),
                        "narration": {"segments": reindexed},
                        "visual": deepcopy(visual),
                        "beats": batch_beats,
                        "meta": {"run_id": run_id, "version": 1, "generated_at": ts},
                    }
                )
                order_counter += 1

        # 1. Title & Opening Overview (introduces lesson + opens full explanation)
        exp_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", explanation) if p.strip()]
        intro_paras: list[str] = [
            f"Welcome to {lesson_title} in {pack.name}. "
            f"In this lesson, we focus on disciplined {lex_term} execution from start to finish."
        ]
        if exp_paragraphs:
            intro_paras.append(exp_paragraphs[0])
        intro_segs = _paragraphs_to_segments(intro_paras)
        _append_scene(
            purpose=f"Introduce {lesson_title} and core fundamentals",
            segments=intro_segs,
            visual={
                "kind": "title_card",
                "title": lesson_title,
                "subtitle": _safe_short(f"{pack.name} — {course_title}", 150, pack.name),
            },
            beats=[{"at_segment": "n1", "element_id": "title", "action": "appear", "offset_ms": 0}],
        )

        # 2. Core Explanation & Worked Examples (complete lesson body in sentence order)
        body_paras: list[str] = list(exp_paragraphs[1:])
        bullet_texts: list[str] = []
        # Extract concise key concepts from body paragraphs first, then worked examples,
        # so the Key Concepts scene always has 3-5 balanced points instead of 1 orphan bullet.
        for para in exp_paragraphs[1:]:
            sents = split_into_sentences(para)
            if sents and len(bullet_texts) < 4:
                bullet_texts.append(sents[0])
        for ex in examples:
            ex_title = str(ex.get("title") or "").strip()
            ex_body = str(ex.get("body") or "").strip()
            if ex_title and ex_title not in bullet_texts:
                bullet_texts.append(ex_title)
            combined = f"Example: {ex_title}. {ex_body}".strip() if ex_title else ex_body
            if combined:
                body_paras.append(combined)

        if len(bullet_texts) < 3:
            for sent in split_into_sentences(explanation):
                if sent not in bullet_texts and len(bullet_texts) < 4:
                    bullet_texts.append(sent)
        if not bullet_texts:
            bullet_texts = [f"Apply {lesson_title} fundamentals consistently."]

        if body_paras:
            body_segs = _paragraphs_to_segments(body_paras)
            bullet_items = [
                {
                    "id": f"pt_{idx + 1}",
                    "text": _safe_short(txt, 115, f"Key point {idx + 1}"),
                }
                for idx, txt in enumerate(bullet_texts[:5])
            ]
            bullet_beats = [
                {
                    "at_segment": f"n{min(len(body_segs), idx + 1)}",
                    "element_id": item["id"],
                    "action": "appear",
                    "offset_ms": 0 if idx == 0 else 150,
                }
                for idx, item in enumerate(bullet_items)
            ]
            _append_scene(
                purpose="Explain core concepts and worked examples from the lesson script",
                segments=body_segs,
                visual={
                    "kind": "bullet_points",
                    "heading": _safe_short(f"{lesson_title}: Key Concepts", 96, "Key Concepts"),
                    "items": bullet_items,
                },
                beats=bullet_beats,
            )

        # 3. Tactical Breakdowns & Generic Schematic (Guardrail 3 compliant)
        tactical_paras: list[str] = []
        for tb in breakdowns:
            tb_title = str(tb.get("title") or "").strip()
            situation = str(tb.get("situation") or "").strip()
            steps = [str(st).strip() for st in (tb.get("steps") or []) if str(st).strip()]
            takeaway = str(tb.get("key_takeaway") or "").strip()
            if tb_title:
                tactical_paras.append(f"Tactical breakdown: {tb_title}.")
            if situation:
                tactical_paras.append(situation)
            if steps:
                tactical_paras.append(" ".join(steps))
            if takeaway:
                tactical_paras.append(f"Key takeaway: {takeaway}")
        if not tactical_paras:
            tactical_paras = [
                "Move from hard cover along the high-ground flank before locking your objective "
                "crossfire.",
                "Keep a fallback route open if defenders contest early.",
            ]
        tactical_segs = _paragraphs_to_segments(tactical_paras)
        tactical_beats: list[dict[str, Any]] = [
            {"at_segment": "n1", "element_id": "route_main", "action": "draw"}
        ]
        if len(tactical_segs) >= 2:
            tactical_beats.append(
                {
                    "at_segment": "n2",
                    "element_id": "route_fallback",
                    "action": "draw",
                    "offset_ms": 200,
                }
            )
        _append_scene(
            purpose="Walk through tactical breakdowns using an original generic schematic",
            segments=tactical_segs,
            visual={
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
            beats=tactical_beats,
        )

        # 4. Practice Drills & Training Routines (Flow Diagram)
        drill_title = _safe_short(
            str(drills[0].get("title", "Execution sequence")) if drills else "Execution sequence",
            72,
            "Execution sequence",
        )
        drill_paras: list[str] = []
        step_labels: list[str] = []
        for drill in drills:
            d_title = str(drill.get("title") or "").strip()
            d_mins = drill.get("duration_minutes")
            d_instrs = [str(x).strip() for x in (drill.get("instructions") or []) if str(x).strip()]
            d_crit = str(drill.get("success_criteria") or "").strip()
            header = f"Practice drill: {d_title}" if d_title else "Practice drill"
            if d_mins:
                header += f" for {d_mins} minutes."
            else:
                header += "."
            drill_paras.append(header)
            if d_instrs:
                drill_paras.append(" ".join(d_instrs))
                for inst in d_instrs:
                    if len(step_labels) < 4:
                        step_labels.append(_safe_short(inst, 72, "Execute step"))
            if d_crit:
                drill_paras.append(f"Success criteria: {d_crit}")
                if len(step_labels) < 4:
                    step_labels.append(_safe_short(d_crit, 72, "Verify success criteria"))
        for routine in routines:
            r_title = str(routine.get("title") or "").strip()
            r_freq = str(routine.get("frequency") or "").strip()
            blocks = [
                f"{b.get('activity', '')} for {b.get('minutes', 5)} minutes"
                for b in (routine.get("blocks") or [])
                if isinstance(b, Mapping) and str(b.get("activity") or "").strip()
            ]
            if r_title:
                desc = f"Training routine: {r_title}"
                if r_freq:
                    desc += f", {r_freq}"
                if blocks:
                    desc += ". " + "; ".join(blocks) + "."
                else:
                    desc += "."
                drill_paras.append(desc)
                if len(step_labels) < 4:
                    step_labels.append(_safe_short(r_title, 72, "Repeat daily routine"))
        if not drill_paras:
            drill_paras = [
                f"Follow the {drill_title} sequence: scan lanes, anchor cover, "
                "commit utility, and trade cleanly."
            ]
        if len(step_labels) < 2:
            step_labels = ["Scan angle", "Anchor cover", "Commit utility", "Trade cleanly"]
        nodes = [{"id": f"step_{idx + 1}", "label": lbl} for idx, lbl in enumerate(step_labels[:4])]
        edges = [
            {
                "id": f"e{idx + 1}",
                "from": nodes[idx]["id"],
                "to": nodes[idx + 1]["id"],
                "label": ("info", "timing", "sync")[idx % 3],
            }
            for idx in range(len(nodes) - 1)
        ]
        drill_segs = _paragraphs_to_segments(drill_paras)
        drill_beats: list[dict[str, Any]] = [
            {"at_segment": "n1", "element_id": nodes[0]["id"], "action": "appear"}
        ]
        if edges:
            drill_beats.append(
                {
                    "at_segment": "n1",
                    "element_id": edges[0]["id"],
                    "action": "draw",
                    "offset_ms": 300,
                }
            )
        _append_scene(
            purpose="Break drills and training routines into a repeatable execution sequence",
            segments=drill_segs,
            visual={
                "kind": "diagram",
                "title": drill_title,
                "layout": "flow_lr",
                "nodes": nodes,
                "edges": edges,
            },
            beats=drill_beats,
        )

        # 5. Match Scenarios & Closing Retention Callout
        scenario_paras: list[str] = []
        closing_callout = ""
        for sc in scenarios:
            sc_title = str(sc.get("title") or "").strip()
            sc_setup = str(sc.get("setup") or "").strip()
            if sc_title:
                scenario_paras.append(f"Match scenario: {sc_title}.")
            if sc_setup:
                scenario_paras.append(sc_setup)
            for dp in sc.get("decision_points") or []:
                if not isinstance(dp, Mapping):
                    continue
                prompt = str(dp.get("prompt") or "").strip()
                rec = str(dp.get("recommended") or "").strip()
                reason = str(dp.get("reasoning") or "").strip()
                parts = [p for p in (prompt, rec, reason) if p]
                if parts:
                    scenario_paras.append(" ".join(parts))
                if not closing_callout and rec:
                    closing_callout = rec
        if not closing_callout:
            first_sents = split_into_sentences(explanation)
            closing_callout = first_sents[0] if first_sents else "Review every decision calmly."
        if not scenario_paras:
            scenario_paras = [closing_callout]
        else:
            scenario_paras.append(f"To wrap up {lesson_title}: {closing_callout}")
        scenario_segs = _paragraphs_to_segments(scenario_paras)
        _append_scene(
            purpose="Apply decisions in match scenarios and reinforce the core habit",
            segments=scenario_segs,
            visual={
                "kind": "callout",
                "tone": "tip",
                "text": _safe_short(closing_callout, 190, "Review every decision calmly."),
            },
            beats=[{"at_segment": "n1", "element_id": "callout", "action": "appear"}],
        )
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
                    for seg in narration["segments"][:40]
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
