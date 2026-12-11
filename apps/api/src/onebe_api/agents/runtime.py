"""Phase 3 runtime agents (Orchestrator through QA)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.agents.schemas import (
    ORCHESTRATOR_BRIEF_SCHEMA,
    RESEARCH_BRIEF_SCHEMA,
    llm_assignment_schema,
    llm_curriculum_schema,
    llm_lesson_schema,
    llm_mcq_schema,
    llm_plan_schema,
    llm_short_answer_schema,
)
from onebe_api.engine import (
    AgentContext,
    AgentOutput,
    AgentRegistry,
    AgentRole,
    PermanentAgentError,
    StepSpec,
    StepTelemetry,
)
from onebe_api.game_packs import GamePack, GamePackRegistry
from onebe_api.llm import ModelClient, ModelConfigurationError, ModelError, ModelSchemaError
from onebe_api.models import (
    AssessmentItemRow,
    CourseRow,
    LessonRow,
    RunStepRow,
    new_id,
    utcnow,
)


def _iso_utc() -> str:
    return utcnow().isoformat().replace("+00:00", "Z")


def _prompt_json(data: dict[str, Any]) -> str:
    return "```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"


def _step_telemetry(raw: dict[str, Any]) -> StepTelemetry:
    return StepTelemetry(
        tokens_in=int(raw.get("tokens_in", 0)),
        tokens_out=int(raw.get("tokens_out", 0)),
        gpu_seconds=float(raw.get("gpu_seconds", 0.0)),
        render_seconds=0.0,
        wall_seconds=float(raw.get("wall_seconds", 0.0)),
    )


def _call_model(
    model: ModelClient,
    *,
    system: str,
    user: str,
    schema: dict[str, Any],
    schema_name: str,
    max_tokens: int = 2048,
    temperature: float = 0.2,
) -> tuple[dict[str, Any], StepTelemetry, str]:
    try:
        res = model.generate_json(
            system=system,
            user=user,
            schema=schema,
            schema_name=schema_name,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    except (ModelConfigurationError, ModelSchemaError) as exc:
        raise PermanentAgentError(str(exc)) from exc
    except ModelError as exc:
        if not exc.retryable:
            raise PermanentAgentError(str(exc)) from exc
        raise
    return (
        dict(res.document),
        _step_telemetry(res.telemetry.as_step_telemetry()),
        res.model_id,
    )


def _meta(context: AgentContext, model_id: str | None = None) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "run_id": context.run_id,
        "version": 1,
        "generated_at": _iso_utc(),
        "edited_by_human": False,
    }
    if model_id and model_id.strip():
        doc["model_id"] = model_id
    return doc


class InvalidClaimSourceError(ValueError):
    """Raised when a client-submitted claim references an unknown Game Pack source id."""

    def __init__(self, unknown_ids: list[str]) -> None:
        self.unknown_ids = unknown_ids
        super().__init__(
            "Unknown knowledge-base source id(s): " + ", ".join(sorted(set(unknown_ids)))
        )


def verify_claims(
    raw_claims: Sequence[Mapping[str, Any]],
    *,
    pack: GamePack,
    registry: GamePackRegistry,
    reject_unknown_sources: bool = False,
) -> list[dict[str, Any]]:
    """Server-owned verification of game claims against verified Game Pack KB entries (PRD §8)."""
    allowed_ids = pack.verified_source_ids()
    kb_by_id = {entry.id: entry for entry in pack.knowledge_base}
    verified: list[dict[str, Any]] = []
    unknown: list[str] = []
    for idx, item in enumerate(raw_claims):
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        if len(text) > 300:
            text = text[:297].rstrip() + "..."
        proposed = [
            str(sid).strip()
            for sid in (item.get("source_ids") or [])
            if isinstance(sid, str) and sid.strip()
        ]
        if reject_unknown_sources:
            for sid in proposed:
                if sid not in kb_by_id:
                    unknown.append(f"claims[{idx}]: {sid}")
        matched_ids = {
            entry.id
            for entry in registry.find_matching_kb_entries(pack.id, text, verified_only=True)
        }
        accepted = list(
            dict.fromkeys(sid for sid in proposed if sid in allowed_ids and sid in matched_ids)
        )
        if accepted:
            verified.append(
                {
                    "text": text,
                    "verification": {"status": "verified", "source_ids": accepted},
                }
            )
        else:
            cited_entries = [kb_by_id[sid] for sid in proposed if sid in kb_by_id]
            if cited_entries and all(
                e.status == "verified" and e.category in {"scope", "ip_policy"}
                for e in cited_entries
            ):
                note = (
                    "Cited Game Pack reference or IP-policy entry cannot verify a factual "
                    "game claim; cite a verified game-fact entry."
                )
            elif cited_entries and any(e.status == "unverified" for e in cited_entries):
                note = "Cited Game Pack entry is itself unverified; keep flagged until verified."
            elif cited_entries:
                note = (
                    "Cited Game Pack entry does not support this claim's text; "
                    "verify before publishing."
                )
            else:
                note = (
                    "No verified Game Pack knowledge-base entry supports this claim; "
                    "verify before publishing."
                )
            verified.append(
                {
                    "text": text,
                    "verification": {
                        "status": "unverified",
                        "note": note,
                    },
                }
            )
    if unknown:
        raise InvalidClaimSourceError(unknown)
    return verified


def _dedupe_str_list(values: Sequence[str], *, min_items: int = 1) -> list[str]:
    result = list(dict.fromkeys(str(v).strip() for v in values if str(v).strip()))
    return result if len(result) >= min_items else list(values)


class OrchestratorAgent:
    """Loads the course inputs, approved plan (if any), and pre-allocated step IDs."""

    name = "orchestrator"
    role = AgentRole.ORCHESTRATOR
    output_schema = ORCHESTRATOR_BRIEF_SCHEMA

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        game_packs: GamePackRegistry,
    ) -> None:
        self._factory = session_factory
        self._packs = game_packs

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        del inputs
        with self._factory() as db:
            course = db.get(CourseRow, context.course_id)
            if course is None:
                raise PermanentAgentError(f"Course {context.course_id} not found")
            pack = self._packs.get(course.game, include_disabled=True)
            if pack is None:
                raise PermanentAgentError(f"Game pack {course.game!r} is not loaded")
            brief: dict[str, Any] = {
                "course_id": course.id,
                "game": course.game,
                "game_name": pack.name,
                "game_patch_version": course.game_patch_version,
                "run_kind": context.run_kind.value,
                "input": dict(course.input_doc),
                "pack_defaults": {
                    "module_count": pack.default_module_count,
                    "lessons_per_module": pack.default_lessons_per_module,
                    "target_video_minutes": pack.default_target_video_minutes,
                },
                "plan": dict(course.plan_doc) if course.plan_doc else None,
            }
            module_specs = context.params.get("module_specs")
            if isinstance(module_specs, list):
                brief["module_specs"] = list(module_specs)
        return AgentOutput(doc=brief)


class ResearchAgent:
    """Collects verified and unverified knowledge-base facts from the course's Game Pack."""

    name = "research"
    role = AgentRole.RESEARCH
    output_schema = RESEARCH_BRIEF_SCHEMA

    def __init__(self, game_packs: GamePackRegistry) -> None:
        self._packs = game_packs

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        del context
        brief = inputs["orchestrator"]
        pack = self._packs.get(str(brief["game"]), include_disabled=True)
        if pack is None:
            raise PermanentAgentError(f"Game pack {brief['game']!r} not found")
        verified_entries = []
        unverified_entries = []
        for entry in pack.knowledge_base:
            item = {
                "id": entry.id,
                "category": entry.category,
                "title": entry.title,
                "fact": entry.fact,
                "tags": list(entry.tags),
                "can_verify_claims": entry.can_verify_claims,
            }
            if entry.status == "verified" and entry.can_verify_claims:
                verified_entries.append(item)
            elif entry.status == "unverified":
                unverified_entries.append(item)
        return AgentOutput(
            doc={
                "game": pack.id,
                "patch_version": pack.patch_version,
                "trademark_notice": pack.trademark_notice,
                "verified_entries": verified_entries,
                "unverified_entries": unverified_entries,
                "verified_source_ids": sorted(pack.verified_source_ids()),
                "real_maps": list(pack.real_maps),
                "real_locations": list(pack.real_locations),
            }
        )


class InstructionalDesignAgent:
    """Infers the editable CoursePlan from the seven inputs and Game Pack defaults (E05-S02)."""

    name = "instructional_design"
    role = AgentRole.INSTRUCTIONAL_DESIGN
    output_schema = "course-plan.schema.json"

    def __init__(self, model: ModelClient) -> None:
        self._model = model

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        brief = inputs["orchestrator"]
        research = inputs["research"]
        system = (
            "You are ONEBE's Instructional Design agent. Infer a realistic esports course plan "
            "from the 7 course inputs and game pack defaults. Required formats always include "
            "text, video, slides, handout. Return JSON matching the schema only."
        )
        prompt_payload = {
            "game": brief["game"],
            "game_name": brief["game_name"],
            "input": brief["input"],
            "pack_defaults": brief["pack_defaults"],
            "verified_facts_count": len(research["verified_entries"]),
        }
        user = "Infer the course plan:\n" + _prompt_json(prompt_payload)
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"
        doc, telemetry, _ = _call_model(
            self._model,
            system=system,
            user=user,
            schema=llm_plan_schema(),
            schema_name="course_plan",
        )
        # Ensure PRD §5 mandatory formats and unique ordering.
        mandatory = ["text", "video", "slides", "handout"]
        extras = [f for f in doc.get("formats", []) if f not in mandatory]
        doc["formats"] = _dedupe_str_list([*mandatory, *extras])
        doc["assessment_types"] = _dedupe_str_list(doc.get("assessment_types", ["multiple_choice"]))
        doc["edited_by_designer"] = False
        return AgentOutput(doc=doc, telemetry=telemetry)


class CurriculumAgent:
    """Generates course frame and curriculum honoring saved CoursePlan (E05-S02, E07-S01/02)."""

    name = "curriculum"
    role = AgentRole.CURRICULUM
    output_schema = "course.schema.json"

    def __init__(self, model: ModelClient) -> None:
        self._model = model

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        brief = inputs["orchestrator"]
        research = inputs["research"]
        plan = brief.get("plan")
        if not isinstance(plan, dict):
            raise PermanentAgentError("Course plan must exist before full course generation")
        module_specs: list[dict[str, Any]] = list(brief.get("module_specs") or [])
        module_count = len(module_specs)
        lessons_per_module = (
            len(module_specs[0]["lessons"]) if module_specs else int(plan["lessons_per_module"])
        )
        if module_count != int(plan["module_count"]):
            raise PermanentAgentError(
                f"Module spec count ({module_count}) does not match plan ({plan['module_count']})"
            )

        system = (
            "You are ONEBE's Curriculum Design agent. Generate a structured esports course frame "
            "(title, description, audience, prerequisites, objectives, outcomes, duration, "
            "pathway) and modules/lessons matching exact module_specs ids, order, and counts. "
            "Every objective id obj-1..obj-N must be covered by at least one lesson and every "
            "module_id must appear in frame.pathway. Return JSON matching the schema only."
        )
        user = "Build the course frame and curriculum:\n" + _prompt_json(
            {
                "game": brief["game"],
                "game_name": brief["game_name"],
                "game_patch_version": brief["game_patch_version"],
                "input": brief["input"],
                "plan": plan,
                "module_specs": module_specs,
                "verified_kb": research["verified_entries"][:4],
            }
        )
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=llm_curriculum_schema(module_count, lessons_per_module),
            schema_name="course_curriculum",
            max_tokens=4096,
        )

        # Enforce pre-allocated module/lesson IDs, objective IDs, and pathway sync.
        raw_objectives = list(brief["input"]["learning_objectives"])
        objectives = [{"id": f"obj-{i + 1}", "text": text} for i, text in enumerate(raw_objectives)]
        obj_ids = [o["id"] for o in objectives]
        frame = dict(raw["frame"])
        frame["objectives"] = objectives
        frame["prerequisites"] = _dedupe_str_list(frame.get("prerequisites", []), min_items=0)[:20]
        frame["outcomes"] = _dedupe_str_list(frame.get("outcomes", [raw_objectives[0]]))[:20]

        modules_out: list[dict[str, Any]] = []
        raw_modules = list(raw["modules"])
        covered_objectives: set[str] = set()
        for m_idx, spec in enumerate(module_specs):
            src_mod = raw_modules[m_idx]
            raw_lessons = list(src_mod["lessons"])
            lessons_out: list[dict[str, Any]] = []
            for l_idx, l_spec in enumerate(spec["lessons"]):
                src_les = raw_lessons[l_idx]
                les_objs = [
                    oid
                    for oid in _dedupe_str_list(src_les.get("objective_ids", []))
                    if oid in obj_ids
                ]
                if not les_objs:
                    les_objs = [obj_ids[(m_idx + l_idx) % len(obj_ids)]]
                covered_objectives.update(les_objs)
                lessons_out.append(
                    {
                        "id": l_spec["id"],
                        "order": l_idx + 1,
                        "title": src_les["title"],
                        "topics": _dedupe_str_list(src_les.get("topics", ["Core fundamentals"]))[
                            :12
                        ],
                        "objective_ids": les_objs,
                        "estimated_minutes": int(src_les.get("estimated_minutes", 20)),
                    }
                )
            modules_out.append(
                {
                    "id": spec["id"],
                    "order": m_idx + 1,
                    "title": src_mod["title"],
                    "summary": src_mod["summary"],
                    "lessons": lessons_out,
                }
            )

        # Ensure every learning objective is covered by at least one lesson (E07-S02).
        missing_objs = [oid for oid in obj_ids if oid not in covered_objectives]
        if missing_objs and modules_out and modules_out[0]["lessons"]:
            first_lesson = modules_out[0]["lessons"][0]
            first_lesson["objective_ids"] = _dedupe_str_list(
                [*first_lesson["objective_ids"], *missing_objs]
            )

        frame["pathway"] = _build_pathway(modules_out)

        course_doc: dict[str, Any] = {
            "id": brief["course_id"],
            "input": dict(brief["input"]),
            "plan": dict(plan),
            "game_patch_version": brief["game_patch_version"],
            "status": "in_review",
            "frame": frame,
            "modules": modules_out,
            "meta": _meta(context, model_id=model_id),
        }
        return AgentOutput(doc=course_doc, telemetry=telemetry)


class ContentAgent:
    """Generates full lesson content with verified vs unverified claims (E07-S03, E07-S04)."""

    name = "content"
    role = AgentRole.CONTENT
    output_schema = "lesson.schema.json"

    def __init__(self, model: ModelClient, game_packs: GamePackRegistry) -> None:
        self._model = model
        self._packs = game_packs

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        brief = inputs["orchestrator"]
        research = inputs["research"]
        course_doc = inputs["curriculum"]
        lesson_id = str(context.params["lesson_id"])
        module_id = str(context.params["module_id"])

        lesson_meta = _find_lesson_meta(course_doc, module_id, lesson_id)
        if lesson_meta is None:
            raise PermanentAgentError(f"Lesson {lesson_id} missing from curriculum output")

        pack = self._packs.get(str(brief["game"]), include_disabled=True)
        if pack is None:
            raise PermanentAgentError(f"Game pack {brief['game']!r} not found")

        system = (
            "You are ONEBE's Content Generation agent. Write clear, accurate esports coaching "
            "content: explanation, game examples, tactical breakdowns (using generic/fictional map "
            "layouts unless explaining named concepts in prose), drills, training routines, "
            "scenarios, and a list of factual claims with optional proposed `source_ids` from the "
            "verified KB. Never invent sources; claims without verified sources stay unsourced. "
            "Return JSON matching the schema only."
        )
        user = "Generate full lesson content:\n" + _prompt_json(
            {
                "game": brief["game"],
                "game_name": brief["game_name"],
                "game_patch_version": brief["game_patch_version"],
                "region": brief["input"]["region"],
                "skill_level": brief["input"]["skill_level"],
                "lesson_id": lesson_id,
                "lesson_title": lesson_meta["title"],
                "topics": lesson_meta["topics"],
                "objective_ids": lesson_meta["objective_ids"],
                "estimated_minutes": lesson_meta.get("estimated_minutes", 20),
                "verified_kb": research["verified_entries"],
                "instructions": context.instructions,
            }
        )
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=llm_lesson_schema(),
            schema_name="lesson_content",
            max_tokens=4096,
        )

        doc = _assemble_lesson_doc(
            context=context,
            course_id=brief["course_id"],
            module_id=module_id,
            lesson_id=lesson_id,
            game_patch_version=brief["game_patch_version"],
            objective_ids=list(lesson_meta["objective_ids"]),
            default_minutes=int(lesson_meta.get("estimated_minutes", 20)),
            raw=raw,
            pack=pack,
            registry=self._packs,
            model_id=model_id,
        )
        return AgentOutput(doc=doc, telemetry=telemetry)


class AssessmentAgent:
    """Generates quizzes and rubric assignments mapped to objectives (E08-S01/02)."""

    name = "assessment"
    role = AgentRole.ASSESSMENT
    output_schema = "assessment-item.schema.json"

    def __init__(self, model: ModelClient) -> None:
        self._model = model

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        brief = inputs["orchestrator"]
        course_doc = inputs["curriculum"]
        item_id = str(context.params["item_id"])
        item_type = str(context.params["item_type"])
        module_id = str(context.params["module_id"])
        lesson_id = context.params.get("lesson_id")
        objective_ids = list(context.params.get("objective_ids") or [])
        if not objective_ids:
            objective_ids = [course_doc["frame"]["objectives"][0]["id"]]
        obj_lookup = {o["id"]: o["text"] for o in course_doc["frame"]["objectives"]}

        lesson_step_key = f"lesson:{lesson_id}:content" if lesson_id else None
        lesson_doc = inputs.get(lesson_step_key) if lesson_step_key else None

        prompt_payload: dict[str, Any] = {
            "game": brief["game"],
            "game_name": brief["game_name"],
            "topic": brief["input"]["topic"],
            "skill_level": brief["input"]["skill_level"],
            "item_type": item_type,
            "objective_ids": objective_ids,
            "objective_text": obj_lookup.get(objective_ids[0], objective_ids[0]),
            "objectives": course_doc["frame"]["objectives"],
            "lesson_title": lesson_doc["title"] if lesson_doc else course_doc["frame"]["title"],
            "instructions": context.instructions,
        }

        schema, schema_name = _select_assessment_schema(item_type)

        system = (
            "You are ONEBE's Assessment Design agent. Write valid esports quizzes (with clear "
            "rationales and explanations) or assignments (with concrete deliverables and "
            "rubric levels + descriptors per level id). Return JSON matching the schema only."
        )
        user = f"Generate a {item_type} assessment item:\n" + _prompt_json(prompt_payload)
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=schema,
            schema_name=schema_name,
        )

        normalized = _normalize_assessment_payload(
            raw,
            item_type=item_type,
            obj_lookup=obj_lookup,
            objective_ids=objective_ids,
        )
        doc = _assemble_assessment_doc(
            context=context,
            course_id=brief["course_id"],
            item_id=item_id,
            module_id=module_id,
            lesson_id=lesson_id,
            item_type=item_type,
            objective_ids=objective_ids,
            normalized=normalized,
            claims=None,
            model_id=model_id,
        )
        return AgentOutput(doc=doc, telemetry=telemetry)


def _build_pathway(modules_out: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "stage": f"Stage {idx + 1}: {mod['title']}"[:100].rstrip(),
            "summary": mod["summary"],
            "module_ids": [mod["id"]],
        }
        for idx, mod in enumerate(modules_out)
    ]


def _assemble_lesson_doc(
    *,
    context: AgentContext,
    course_id: str,
    module_id: str,
    lesson_id: str,
    game_patch_version: str,
    objective_ids: list[str],
    default_minutes: int,
    raw: Mapping[str, Any],
    pack: GamePack,
    registry: GamePackRegistry,
    model_id: str,
) -> dict[str, Any]:
    verified_claims = verify_claims(raw.get("claims", []), pack=pack, registry=registry)
    return {
        "id": lesson_id,
        "course_id": course_id,
        "module_id": module_id,
        "title": raw["title"],
        "objective_ids": objective_ids,
        "game_patch_version": game_patch_version,
        "estimated_minutes": int(raw.get("estimated_minutes", default_minutes)),
        "explanation": raw["explanation"],
        "examples": raw["examples"],
        "tactical_breakdowns": raw["tactical_breakdowns"],
        "drills": raw["drills"],
        "training_routines": raw["training_routines"],
        "scenarios": raw["scenarios"],
        "claims": verified_claims,
        "meta": _meta(context, model_id=model_id),
    }


def _assemble_assessment_doc(
    *,
    context: AgentContext,
    course_id: str,
    item_id: str,
    module_id: str,
    lesson_id: Any,
    item_type: str,
    objective_ids: list[str],
    normalized: Mapping[str, Any],
    claims: list[dict[str, Any]] | None,
    model_id: str,
) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "id": item_id,
        "course_id": course_id,
        "module_id": module_id,
        **({"lesson_id": str(lesson_id)} if lesson_id else {}),
        "type": item_type,
        "objective_ids": objective_ids,
        **normalized,
        "meta": _meta(context, model_id=model_id),
    }
    if claims:
        doc["claims"] = claims
    return doc


def _find_lesson_meta(
    course_doc: Mapping[str, Any],
    module_id: str | None,
    lesson_id: str,
) -> dict[str, Any] | None:
    for mod in course_doc.get("modules", []):
        if module_id is not None and mod.get("id") != module_id:
            continue
        for les in mod.get("lessons", []):
            if les.get("id") == lesson_id:
                return dict(les)
    return None


def _select_assessment_schema(item_type: str) -> tuple[dict[str, Any], str]:
    if item_type == "multiple_choice":
        return llm_mcq_schema(), "quiz_mcq"
    if item_type == "short_answer":
        return llm_short_answer_schema(), "quiz_short_answer"
    if item_type == "assignment":
        return llm_assignment_schema(), "assessment_assignment"
    raise PermanentAgentError(f"Unsupported assessment item_type: {item_type!r}")


def _normalize_assessment_payload(
    raw: dict[str, Any],
    *,
    item_type: str,
    obj_lookup: Mapping[str, str],
    objective_ids: list[str],
) -> dict[str, Any]:
    """Normalize MCQ option IDs / single correct answer and assignment rubric level IDs/keys."""
    data = dict(raw)
    if item_type == "multiple_choice":
        opts = list(data["options"])
        correct_indices = [idx for idx, opt in enumerate(opts) if opt.get("correct")]
        first_ok = correct_indices[0] if correct_indices else 0
        data["options"] = [
            {
                **opt,
                "id": chr(ord("a") + idx),
                "correct": idx == first_ok,
            }
            for idx, opt in enumerate(opts)
        ]
    elif item_type == "assignment":
        raw_levels = list(data["rubric"]["levels"])
        seen_level_ids: set[str] = set()
        levels: list[dict[str, Any]] = []
        id_remap: list[tuple[str, str]] = []
        for idx, lvl in enumerate(raw_levels):
            orig_id = str(lvl["id"]).strip() or f"lvl_{idx + 1}"
            uniq_id = orig_id
            if uniq_id in seen_level_ids:
                suffix = idx + 1
                prefix = orig_id[:16]
                while f"{prefix}_{suffix}" in seen_level_ids:
                    suffix += 1
                uniq_id = f"{prefix}_{suffix}"
            seen_level_ids.add(uniq_id)
            levels.append({**lvl, "id": uniq_id})
            id_remap.append((orig_id, uniq_id))
        fixed_criteria = []
        for crit in data["rubric"]["criteria"]:
            crit_objs = [
                oid for oid in _dedupe_str_list(crit.get("objective_ids", [])) if oid in obj_lookup
            ] or list(objective_ids)
            src_desc = dict(crit.get("descriptors", {}))
            aligned = {
                uniq_id: str(
                    src_desc.get(uniq_id)
                    or src_desc.get(orig_id)
                    or f"{crit['name']} at {uniq_id} level."
                )
                for orig_id, uniq_id in id_remap
            }
            fixed_criteria.append(
                {
                    "name": crit["name"],
                    "objective_ids": crit_objs,
                    "descriptors": aligned,
                }
            )
        data["rubric"] = {"levels": levels, "criteria": fixed_criteria}
    return data


class RefinementAgent:
    """Applies designer instructions to an existing lesson, assessment, or course (PRD §9)."""

    role = AgentRole.REFINEMENT

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        model: ModelClient,
        game_packs: GamePackRegistry,
        name: str = "refinement",
        target_kind: Literal["lesson", "assessment_item", "course"] = "lesson",
        output_schema: str = "lesson.schema.json",
    ) -> None:
        self._factory = session_factory
        self._model = model
        self._packs = game_packs
        self.name = name
        self._target_kind = target_kind
        self.output_schema = output_schema

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        if self._target_kind == "lesson":
            return self._refine_lesson(context, inputs)
        if self._target_kind == "assessment_item":
            return self._refine_assessment_item(context, inputs)
        if self._target_kind == "course":
            return self._refine_course(context, inputs)
        raise PermanentAgentError(f"Unsupported refinement target kind: {self._target_kind!r}")

    def _refine_lesson(
        self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]
    ) -> AgentOutput:
        brief = inputs["orchestrator"]
        research = inputs["research"]
        fallback_course = inputs["curriculum"]
        lesson_id = str(context.params["lesson_id"])
        fallback_mod = str(context.params["module_id"])

        with self._factory() as db:
            course = db.get(CourseRow, context.course_id)
            lesson_row = db.get(LessonRow, lesson_id)
            live_course_doc = (
                dict(course.course_doc) if course and course.course_doc else fallback_course
            )
            existing_lesson = deepcopy(lesson_row.doc) if lesson_row is not None else None

        pack = self._packs.get(str(brief["game"]), include_disabled=True)
        if pack is None:
            raise PermanentAgentError(f"Game pack {brief['game']!r} not found")

        module_id = str(existing_lesson["module_id"]) if existing_lesson else fallback_mod
        lesson_meta = _find_lesson_meta(live_course_doc, None, lesson_id) or _find_lesson_meta(
            fallback_course, fallback_mod, lesson_id
        )
        objective_ids = (
            list(existing_lesson["objective_ids"])
            if existing_lesson
            else list(lesson_meta["objective_ids"])
            if lesson_meta
            else [live_course_doc["frame"]["objectives"][0]["id"]]
        )
        raw_minutes = existing_lesson.get("estimated_minutes") if existing_lesson else None
        estimated_minutes = int(
            raw_minutes
            if raw_minutes is not None
            else (lesson_meta or {}).get("estimated_minutes", 20)
        )
        lesson_title = (
            str(existing_lesson["title"])
            if existing_lesson
            else str((lesson_meta or {}).get("title", "Refined Lesson"))
        )

        system = (
            "You are ONEBE's Refinement agent. Update the existing esports lesson according to "
            "the designer's instructions while preserving accuracy, claim verification discipline, "
            "and valid lesson JSON structure. Never invent KB source IDs."
        )
        user = "Refine the existing lesson content:\n" + _prompt_json(
            {
                "game": brief["game"],
                "game_name": brief["game_name"],
                "game_patch_version": brief["game_patch_version"],
                "region": brief["input"]["region"],
                "skill_level": brief["input"]["skill_level"],
                "lesson_id": lesson_id,
                "lesson_title": lesson_title,
                "topics": (lesson_meta or {}).get("topics", ["Core fundamentals"]),
                "objective_ids": objective_ids,
                "estimated_minutes": estimated_minutes,
                "verified_kb": research["verified_entries"],
                "existing_lesson": existing_lesson,
                "instructions": context.instructions,
            }
        )
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=llm_lesson_schema(),
            schema_name="lesson_refine",
            max_tokens=4096,
        )

        doc = _assemble_lesson_doc(
            context=context,
            course_id=brief["course_id"],
            module_id=module_id,
            lesson_id=lesson_id,
            game_patch_version=brief["game_patch_version"],
            objective_ids=objective_ids,
            default_minutes=estimated_minutes,
            raw=raw,
            pack=pack,
            registry=self._packs,
            model_id=model_id,
        )
        return AgentOutput(doc=doc, telemetry=telemetry)

    def _refine_assessment_item(
        self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]
    ) -> AgentOutput:
        brief = inputs["orchestrator"]
        fallback_course = inputs["curriculum"]
        item_id = str(context.params["item_id"])
        fallback_type = str(context.params["item_type"])
        fallback_mod = str(context.params["module_id"])
        fallback_lesson = context.params.get("lesson_id")
        fallback_objs = list(context.params.get("objective_ids") or [])

        with self._factory() as db:
            course = db.get(CourseRow, context.course_id)
            item_row = db.get(AssessmentItemRow, item_id)
            existing_item = deepcopy(item_row.doc) if item_row is not None else None
            live_course_doc = (
                dict(course.course_doc) if course and course.course_doc else fallback_course
            )

            item_type = str(existing_item["type"]) if existing_item else fallback_type
            module_id = str(existing_item["module_id"]) if existing_item else fallback_mod
            lesson_id = existing_item.get("lesson_id") if existing_item else fallback_lesson
            objective_ids = (
                list(existing_item["objective_ids"])
                if existing_item
                else (fallback_objs or [live_course_doc["frame"]["objectives"][0]["id"]])
            )

            lesson_doc: dict[str, Any] | None = None
            if lesson_id:
                lesson_step_key = f"lesson:{lesson_id}:content"
                lesson_step_status = db.execute(
                    select(RunStepRow.status).where(
                        RunStepRow.run_id == context.run_id,
                        RunStepRow.step_key == lesson_step_key,
                    )
                ).scalar_one_or_none()
                if lesson_step_status == "succeeded" and lesson_step_key in inputs:
                    lesson_doc = dict(inputs[lesson_step_key])
                else:
                    l_row = db.get(LessonRow, str(lesson_id))
                    if l_row is not None:
                        lesson_doc = deepcopy(l_row.doc)
                    elif lesson_step_key in inputs:
                        lesson_doc = dict(inputs[lesson_step_key])

        obj_lookup = {o["id"]: o["text"] for o in live_course_doc["frame"]["objectives"]}
        schema, base_schema_name = _select_assessment_schema(item_type)
        system = (
            "You are ONEBE's Refinement agent. Update the existing assessment item according to "
            "the designer's instructions while keeping aligned objectives, unambiguous answers or "
            "rubrics, and valid JSON schema compliance."
        )
        user = f"Refine the {item_type} assessment item:\n" + _prompt_json(
            {
                "game": brief["game"],
                "game_name": brief["game_name"],
                "topic": brief["input"]["topic"],
                "skill_level": brief["input"]["skill_level"],
                "item_type": item_type,
                "objective_ids": objective_ids,
                "objective_text": obj_lookup.get(objective_ids[0], objective_ids[0]),
                "objectives": live_course_doc["frame"]["objectives"],
                "lesson_title": (
                    lesson_doc["title"] if lesson_doc else live_course_doc["frame"]["title"]
                ),
                "existing_item": existing_item,
                "instructions": context.instructions,
            }
        )
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=schema,
            schema_name=f"{base_schema_name}_refine",
        )
        normalized = _normalize_assessment_payload(
            raw,
            item_type=item_type,
            obj_lookup=obj_lookup,
            objective_ids=objective_ids,
        )
        preserved_claims: list[dict[str, Any]] | None = None
        if existing_item and existing_item.get("claims"):
            pack = self._packs.get(str(brief["game"]), include_disabled=True)
            raw_claims = [
                {
                    "text": str(c["text"]),
                    **(
                        {"source_ids": list(c["verification"]["source_ids"])}
                        if isinstance(c.get("verification"), Mapping)
                        and c["verification"].get("source_ids")
                        else {}
                    ),
                }
                for c in existing_item["claims"]
                if isinstance(c, Mapping) and isinstance(c.get("text"), str)
            ]
            if pack is not None and raw_claims:
                preserved_claims = verify_claims(raw_claims, pack=pack, registry=self._packs)

        doc = _assemble_assessment_doc(
            context=context,
            course_id=brief["course_id"],
            item_id=item_id,
            module_id=module_id,
            lesson_id=lesson_id,
            item_type=item_type,
            objective_ids=objective_ids,
            normalized=normalized,
            claims=preserved_claims,
            model_id=model_id,
        )
        return AgentOutput(doc=doc, telemetry=telemetry)

    def _refine_course(
        self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]
    ) -> AgentOutput:
        brief = inputs["orchestrator"]
        research = inputs["research"]
        with self._factory() as db:
            course = db.get(CourseRow, context.course_id)
            if course is None or course.course_doc is None:
                raise PermanentAgentError(f"Course {context.course_id} has no course document")
            existing_course = deepcopy(course.course_doc)

        existing_modules = list(existing_course.get("modules", []))
        existing_objectives = list(existing_course["frame"]["objectives"])
        obj_ids = [str(o["id"]) for o in existing_objectives]

        system = (
            "You are ONEBE's Refinement agent. Update the course frame and module/lesson "
            "curriculum summaries according to the designer's instructions while preserving "
            "existing module and lesson IDs and objective coverage. Return JSON matching schema."
        )
        user = "Refine the course curriculum structure:\n" + _prompt_json(
            {
                "game": brief["game"],
                "game_name": brief["game_name"],
                "game_patch_version": brief["game_patch_version"],
                "input": brief["input"],
                "existing_course": {
                    "frame": existing_course["frame"],
                    "modules": existing_modules,
                },
                "verified_kb": research["verified_entries"][:4],
                "instructions": context.instructions,
            }
        )
        if context.previous_error:
            user += f"\nPrevious validation error to fix: {context.previous_error}"

        raw, telemetry, model_id = _call_model(
            self._model,
            system=system,
            user=user,
            schema=llm_curriculum_schema(len(existing_modules), lessons_per_module=None),
            schema_name="course_refine",
            max_tokens=4096,
        )

        frame = dict(raw["frame"])
        frame["objectives"] = existing_objectives
        frame["prerequisites"] = _dedupe_str_list(frame.get("prerequisites", []), min_items=0)[:20]
        frame["outcomes"] = _dedupe_str_list(
            frame.get("outcomes", existing_course["frame"].get("outcomes", [obj_ids[0]]))
        )[:20]

        modules_out: list[dict[str, Any]] = []
        raw_modules = list(raw["modules"])
        for m_idx, orig_mod in enumerate(existing_modules):
            src_mod = raw_modules[m_idx] if m_idx < len(raw_modules) else orig_mod
            raw_lessons = list(src_mod.get("lessons", []))
            lessons_out: list[dict[str, Any]] = []
            for l_idx, orig_les in enumerate(orig_mod.get("lessons", [])):
                src_les = raw_lessons[l_idx] if l_idx < len(raw_lessons) else orig_les
                les_objs = [
                    oid
                    for oid in _dedupe_str_list(
                        src_les.get("objective_ids", orig_les["objective_ids"])
                    )
                    if oid in obj_ids
                ] or list(orig_les["objective_ids"])
                lessons_out.append(
                    {
                        "id": str(orig_les["id"]),
                        "order": l_idx + 1,
                        "title": str(src_les.get("title", orig_les["title"])),
                        "topics": _dedupe_str_list(
                            src_les.get("topics", orig_les.get("topics", ["Core fundamentals"]))
                        )[:12],
                        "objective_ids": les_objs,
                        "estimated_minutes": int(
                            src_les.get("estimated_minutes", orig_les.get("estimated_minutes", 20))
                        ),
                    }
                )
            modules_out.append(
                {
                    "id": str(orig_mod["id"]),
                    "order": m_idx + 1,
                    "title": str(src_mod.get("title", orig_mod["title"])),
                    "summary": str(src_mod.get("summary", orig_mod["summary"])),
                    "lessons": lessons_out,
                }
            )

        frame["pathway"] = _build_pathway(modules_out)

        course_doc: dict[str, Any] = {
            "id": brief["course_id"],
            "input": dict(existing_course["input"]),
            "plan": dict(existing_course["plan"]) if existing_course.get("plan") else brief["plan"],
            "game_patch_version": brief["game_patch_version"],
            "status": str(existing_course.get("status", "in_review")),
            "frame": frame,
            "modules": modules_out,
            "meta": _meta(context, model_id=model_id),
        }
        return AgentOutput(doc=course_doc, telemetry=telemetry)


class PreserveStepAgent:
    """Zero-LLM passthrough keeping untouched steps intact during targeted regeneration."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        name: str,
        role: AgentRole,
        target_kind: Literal["lesson", "assessment_item"],
        output_schema: str,
    ) -> None:
        self._factory = session_factory
        self.name = name
        self.role = role
        self._target_kind = target_kind
        self.output_schema = output_schema

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        del inputs
        with self._factory() as db:
            if self._target_kind == "lesson":
                row = db.get(LessonRow, str(context.params["lesson_id"]))
                if row is not None and row.course_id == context.course_id:
                    return AgentOutput(doc=deepcopy(row.doc))
            else:
                item_row = db.get(AssessmentItemRow, str(context.params["item_id"]))
                if item_row is not None and item_row.course_id == context.course_id:
                    return AgentOutput(doc=deepcopy(item_row.doc))
            source_step_id = db.execute(
                select(RunStepRow.source_step_id).where(
                    RunStepRow.run_id == context.run_id,
                    RunStepRow.step_key == context.step_key,
                )
            ).scalar_one_or_none()
            if source_step_id is not None:
                source_step = db.get(RunStepRow, source_step_id)
                if source_step is not None and isinstance(source_step.output_doc, dict):
                    return AgentOutput(doc=deepcopy(source_step.output_doc))
        raise PermanentAgentError(f"Missing preserved output for step {context.step_key}")


def evaluate_qa_report(
    *,
    course_doc: Mapping[str, Any],
    pack: GamePack,
    lesson_docs: Mapping[str, Mapping[str, Any]],
    assessment_docs: Mapping[str, Mapping[str, Any]],
    review: Mapping[str, Any] | None = None,
    scene_docs: Sequence[Mapping[str, Any]] = (),
    media_assets: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Compute a deterministic qa-report.schema.json document for a course snapshot."""
    checks: list[dict[str, Any]] = []
    modules = list(course_doc.get("modules", []))
    actual_mods = len(modules)
    expected_lessons = sum(len(m.get("lessons", [])) for m in modules)
    has_all_lessons = (
        actual_mods >= 1 and expected_lessons >= 1 and len(lesson_docs) == expected_lessons
    )
    plan = course_doc.get("plan") or {}
    planned_mods = int(plan.get("module_count", actual_mods)) if modules else 0
    checks.append(
        {
            "check_id": "structure.curriculum_counts",
            "category": "structure",
            "status": "pass" if has_all_lessons else "fail",
            "severity": "info" if has_all_lessons else "high",
            "message": (
                f"Course structure complete ({actual_mods} modules, {len(lesson_docs)} lessons"
                + ("" if actual_mods == planned_mods else f"; edited from plan {planned_mods}")
                + ")."
                if has_all_lessons
                else (
                    f"Expected {expected_lessons} lesson documents across "
                    f"{actual_mods} modules; found {len(lesson_docs)}."
                )
            ),
            "target": {"kind": "course", "id": course_doc["id"]},
        }
    )

    item_types = {doc.get("type") for doc in assessment_docs.values()}
    has_quiz = bool(
        item_types & {"multiple_choice", "multiple_select", "true_false", "short_answer"}
    )
    has_assignment = "assignment" in item_types
    checks.append(
        {
            "check_id": "assessment.types_present",
            "category": "assessment",
            "status": "pass" if (has_quiz and has_assignment) else "warn",
            "severity": "info" if (has_quiz and has_assignment) else "medium",
            "message": (
                f"Generated {len(assessment_docs)} assessment items including quizzes and "
                "a rubric assignment."
                if (has_quiz and has_assignment)
                else "Course is missing either a quiz item or a rubric-backed assignment."
            ),
            "target": {"kind": "course", "id": course_doc["id"]},
        }
    )

    coverage_rows: list[dict[str, Any]] = []
    all_covered = True
    for obj in course_doc["frame"]["objectives"]:
        oid = obj["id"]
        l_ids = [doc["id"] for doc in lesson_docs.values() if oid in doc.get("objective_ids", [])]
        a_ids = [
            doc["id"] for doc in assessment_docs.values() if oid in doc.get("objective_ids", [])
        ]
        covered = bool(l_ids and a_ids)
        if not covered:
            all_covered = False
        coverage_rows.append(
            {
                "objective_id": oid,
                "lesson_ids": l_ids,
                "assessment_item_ids": a_ids,
                "covered": covered,
            }
        )
    checks.append(
        {
            "check_id": "objective_coverage.complete",
            "category": "objective_coverage",
            "status": "pass" if all_covered else "fail",
            "severity": "info" if all_covered else "high",
            "message": (
                "Every learning objective is covered by at least one lesson and one "
                "assessment item."
                if all_covered
                else "One or more learning objectives lack lesson or assessment coverage."
            ),
            "target": {"kind": "course", "id": course_doc["id"]},
        }
    )

    unverified_count = 0
    first_unverified_lesson: str | None = None
    for doc in (*lesson_docs.values(), *assessment_docs.values()):
        for claim in doc.get("claims", []):
            if claim.get("verification", {}).get("status") != "verified":
                unverified_count += 1
                if first_unverified_lesson is None and str(doc.get("id", "")).startswith("les_"):
                    first_unverified_lesson = str(doc["id"])
    unverified_target = (
        {"kind": "lesson", "id": first_unverified_lesson}
        if first_unverified_lesson is not None
        else {"kind": "course", "id": course_doc["id"]}
    )
    checks.append(
        {
            "check_id": "unverified_claims.review_needed",
            "category": "unverified_claims",
            "status": "warn" if unverified_count > 0 else "pass",
            "severity": "medium" if unverified_count > 0 else "info",
            "message": (
                f"{unverified_count} game claim(s) lack verified Game Pack sources and require "
                "domain review."
                if unverified_count > 0
                else "All factual claims match verified Game Pack knowledge-base entries."
            ),
            "target": unverified_target,
            "measured": unverified_count,
        }
    )

    map_hits: list[str] = []
    bad_scene_id: str | None = None
    for doc in lesson_docs.values():
        for tb in doc.get("tactical_breakdowns", []):
            if tb.get("diagram_ref"):
                map_hits.extend(pack.find_real_map_references([tb.get("title", "")]))
    for scene in scene_docs:
        visual = scene.get("visual")
        if not isinstance(visual, Mapping) or visual.get("kind") != "tactical_map":
            continue
        texts: list[str] = []
        if isinstance(visual.get("title"), str):
            texts.append(visual["title"])
        for bucket in ("zones", "markers", "paths"):
            for entry in visual.get(bucket, []):
                if isinstance(entry, Mapping) and isinstance(entry.get("label"), str):
                    texts.append(entry["label"])
        hits = pack.find_real_map_references(texts)
        if hits:
            map_hits.extend(hits)
            if bad_scene_id is None and isinstance(scene.get("id"), str):
                bad_scene_id = scene["id"]

    checks.append(
        {
            "check_id": "ip_safety.tactical_schematics",
            "category": "ip_safety",
            "status": "fail" if (map_hits and bad_scene_id) else ("warn" if map_hits else "pass"),
            "severity": "high"
            if (map_hits and bad_scene_id)
            else ("medium" if map_hits else "info"),
            "message": (
                f"Real map terms found on schematic visuals: {sorted(set(map_hits))}"
                if map_hits
                else "Tactical breakdowns and map schematics use generic naming only."
            ),
            "target": (
                {"kind": "scene", "id": bad_scene_id}
                if bad_scene_id is not None
                else {"kind": "course", "id": course_doc["id"]}
            ),
        }
    )

    if scene_docs:
        allowed_kinds = {
            "title_card",
            "bullet_points",
            "tactical_map",
            "diagram",
            "chart",
            "comparison",
            "callout",
        }
        avatar_re = re.compile(
            r"\b(?:avatar|talking[\s_-]?head|lip[\s_-]?sync|presenter[\s_-]?video|heygen|d-id)\b",
            re.IGNORECASE,
        )
        avatar_bad_scene: str | None = None
        for scene in scene_docs:
            visual = scene.get("visual")
            kind = str(visual.get("kind", "")) if isinstance(visual, Mapping) else ""
            if kind not in allowed_kinds or avatar_re.search(json.dumps(visual)):
                avatar_bad_scene = (
                    str(scene.get("id")) if isinstance(scene.get("id"), str) else None
                )
                break
        checks.append(
            {
                "check_id": "ip_safety.no_avatars",
                "category": "ip_safety",
                "status": "fail" if avatar_bad_scene else "pass",
                "severity": "critical" if avatar_bad_scene else "info",
                "message": (
                    "All storyboard scenes use abstract/schematic visuals with zero presenters."
                    if not avatar_bad_scene
                    else "Disallowed presenter/avatar reference found in storyboard visual."
                ),
                "target": (
                    {"kind": "scene", "id": avatar_bad_scene}
                    if avatar_bad_scene is not None
                    else {"kind": "course", "id": course_doc["id"]}
                ),
            }
        )

    if media_assets:
        vtt_ok = True
        for asset in media_assets:
            meta = asset.get("metadata") or asset.get("metadata_doc") or {}
            if (
                asset.get("kind") == "subtitles_vtt"
                and isinstance(meta, Mapping)
                and (int(meta.get("max_lines", 2)) > 2 or int(meta.get("max_chars", 42)) > 42)
            ):
                vtt_ok = False
        has_video = any(a.get("kind") == "video_mp4" for a in media_assets)
        checks.append(
            {
                "check_id": "accessibility.subtitles_2x42",
                "category": "accessibility",
                "status": "pass" if vtt_ok else "fail",
                "severity": "info" if vtt_ok else "high",
                "message": (
                    "WebVTT subtitle cues obey 2-line x 42-char ceiling."
                    if vtt_ok
                    else "WebVTT subtitle cue exceeds 2-line x 42-char accessibility limit."
                ),
                "target": {"kind": "course", "id": course_doc["id"]},
            }
        )
        checks.append(
            {
                "check_id": "media.assets_present",
                "category": "media",
                "status": "pass" if has_video else "warn",
                "severity": "info" if has_video else "medium",
                "message": (
                    f"Produced {len(media_assets)} media asset(s) including lesson MP4/VTT."
                    if has_video
                    else "Storyboard exists without rendered lesson MP4 assets yet."
                ),
                "target": {"kind": "course", "id": course_doc["id"]},
            }
        )

    passed = sum(1 for c in checks if c["status"] == "pass")
    warnings = sum(1 for c in checks if c["status"] == "warn")
    failures = sum(1 for c in checks if c["status"] == "fail")
    overall = "fail" if failures > 0 else ("warn" if warnings > 0 else "pass")

    return {
        "id": new_id("qar"),
        "course_id": course_doc["id"],
        "course_version": int(course_doc.get("meta", {}).get("version", 1)),
        "generated_at": _iso_utc(),
        "summary": {
            "status": overall,
            "passed": passed,
            "warnings": warnings,
            "failures": failures,
            "unverified_claims": unverified_count,
        },
        "objective_coverage": coverage_rows,
        "checks": checks,
        "review": dict(review) if review is not None else {"status": "pending"},
    }


class QaAgent:
    """Runs deterministic quality, objective coverage, unverified-claim, and IP checks (E10-S01)."""

    name = "qa"
    role = AgentRole.QA
    output_schema = "qa-report.schema.json"

    def __init__(self, game_packs: GamePackRegistry) -> None:
        self._packs = game_packs

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        brief = inputs["orchestrator"]
        course_doc = inputs["curriculum"]
        pack = self._packs.get(str(brief["game"]), include_disabled=True)
        if pack is None:
            raise PermanentAgentError(f"Game pack {brief['game']!r} not found")

        lesson_docs = {
            key: doc
            for key, doc in inputs.items()
            if key.startswith("lesson:") and key.endswith(":content")
        }
        assessment_docs = {key: doc for key, doc in inputs.items() if key.startswith("assessment:")}
        return AgentOutput(
            doc=evaluate_qa_report(
                course_doc=course_doc,
                pack=pack,
                lesson_docs=lesson_docs,
                assessment_docs=assessment_docs,
            )
        )


@dataclass(frozen=True)
class ModuleAllocation:
    id: str
    lessons: tuple[dict[str, str], ...]

    def to_param(self) -> dict[str, Any]:
        return {"id": self.id, "lessons": list(self.lessons)}


def build_phase3_registry(
    *,
    session_factory: sessionmaker[Session],
    game_packs: GamePackRegistry,
    model: ModelClient,
) -> AgentRegistry:
    """Register all nine runtime agent roles sharing the single ModelClient (E06-S03, E09-S03)."""
    from onebe_api.agents.media_agent import MediaProductionAgent

    return AgentRegistry(
        [
            OrchestratorAgent(session_factory, game_packs),
            ResearchAgent(game_packs),
            InstructionalDesignAgent(model),
            CurriculumAgent(model),
            ContentAgent(model, game_packs),
            AssessmentAgent(model),
            MediaProductionAgent(model, game_packs),
            QaAgent(game_packs),
            RefinementAgent(
                session_factory=session_factory,
                model=model,
                game_packs=game_packs,
                name="refinement",
                target_kind="lesson",
                output_schema="lesson.schema.json",
            ),
            RefinementAgent(
                session_factory=session_factory,
                model=model,
                game_packs=game_packs,
                name="refinement:lesson",
                target_kind="lesson",
                output_schema="lesson.schema.json",
            ),
            RefinementAgent(
                session_factory=session_factory,
                model=model,
                game_packs=game_packs,
                name="refinement:assessment_item",
                target_kind="assessment_item",
                output_schema="assessment-item.schema.json",
            ),
            RefinementAgent(
                session_factory=session_factory,
                model=model,
                game_packs=game_packs,
                name="refinement:course",
                target_kind="course",
                output_schema="course.schema.json",
            ),
            PreserveStepAgent(
                session_factory=session_factory,
                name="preserve:lesson",
                role=AgentRole.CONTENT,
                target_kind="lesson",
                output_schema="lesson.schema.json",
            ),
            PreserveStepAgent(
                session_factory=session_factory,
                name="preserve:assessment_item",
                role=AgentRole.ASSESSMENT,
                target_kind="assessment_item",
                output_schema="assessment-item.schema.json",
            ),
        ]
    )


def build_plan_steps() -> list[StepSpec]:
    """Step DAG for `stage='plan'` (inferring CoursePlan from the seven inputs)."""
    return [
        StepSpec(key="orchestrator", agent="orchestrator"),
        StepSpec(key="research", agent="research", depends_on=("orchestrator",)),
        StepSpec(
            key="plan",
            agent="instructional_design",
            depends_on=("orchestrator", "research"),
        ),
    ]


def build_full_steps(
    *,
    plan_doc: Mapping[str, Any],
    input_doc: Mapping[str, Any],
) -> list[StepSpec]:
    """Step DAG for `stage='full'`: curriculum -> lessons -> assessments -> QA."""
    module_count = int(plan_doc["module_count"])
    lessons_per_module = int(plan_doc["lessons_per_module"])
    raw_objectives = list(input_doc["learning_objectives"])
    obj_ids = [f"obj-{i + 1}" for i in range(len(raw_objectives))]

    allocations: list[ModuleAllocation] = []
    lesson_step_keys: list[str] = []
    assessment_specs: list[StepSpec] = []

    for m_idx in range(module_count):
        mod_id = new_id("mod")
        lesson_entries: list[dict[str, str]] = []
        for l_idx in range(lessons_per_module):
            les_id = new_id("les")
            lesson_key = f"lesson:{les_id}:content"
            lesson_entries.append({"id": les_id})
            lesson_step_keys.append(lesson_key)

            item_id = new_id("itm")
            obj_id = obj_ids[(m_idx * lessons_per_module + l_idx) % len(obj_ids)]
            quiz_type = (
                "short_answer"
                if (
                    (m_idx * lessons_per_module + l_idx) % 2 == 1
                    and "short_answer" in plan_doc.get("assessment_types", [])
                )
                else "multiple_choice"
            )
            assessment_specs.append(
                StepSpec(
                    key=f"assessment:{item_id}",
                    agent="assessment",
                    depends_on=("orchestrator", "curriculum", lesson_key),
                    params={
                        "item_id": item_id,
                        "item_type": quiz_type,
                        "module_id": mod_id,
                        "lesson_id": les_id,
                        "objective_ids": [obj_id],
                    },
                )
            )
        allocations.append(ModuleAllocation(id=mod_id, lessons=tuple(lesson_entries)))

    # Capstone assignment mapped across all course objectives (E08-S02).
    assignment_id = new_id("itm")
    capstone_spec = StepSpec(
        key=f"assessment:{assignment_id}",
        agent="assessment",
        depends_on=("orchestrator", "curriculum", *lesson_step_keys),
        params={
            "item_id": assignment_id,
            "item_type": "assignment",
            "module_id": allocations[0].id,
            "objective_ids": obj_ids,
        },
    )
    assessment_specs.append(capstone_spec)

    steps: list[StepSpec] = [
        StepSpec(
            key="orchestrator",
            agent="orchestrator",
            params={"module_specs": [alloc.to_param() for alloc in allocations]},
        ),
        StepSpec(key="research", agent="research", depends_on=("orchestrator",)),
        StepSpec(key="curriculum", agent="curriculum", depends_on=("orchestrator", "research")),
    ]
    for alloc in allocations:
        for les in alloc.lessons:
            steps.append(
                StepSpec(
                    key=f"lesson:{les['id']}:content",
                    agent="content",
                    depends_on=("orchestrator", "research", "curriculum"),
                    params={"module_id": alloc.id, "lesson_id": les["id"]},
                )
            )
    steps.extend(assessment_specs)
    steps.append(
        StepSpec(
            key="qa",
            agent="qa",
            depends_on=(
                "orchestrator",
                "curriculum",
                *lesson_step_keys,
                *(spec.key for spec in assessment_specs),
            ),
        )
    )
    return steps
