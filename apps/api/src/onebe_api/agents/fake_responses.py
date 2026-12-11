"""Deterministic, game-aware responses for `FakeModelClient` (local dev, CI, E2E)."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from typing import Any

from onebe_api.game_packs import GamePackRegistry
from onebe_api.llm import FakeCall, FakeModelClient

_INPUT_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)


def _extract_payload(prompt: str) -> dict[str, Any]:
    match = _INPUT_RE.search(prompt)
    if not match:
        return {}
    try:
        data = json.loads(match.group(1))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


_GAME_THEMES: dict[str, dict[str, Any]] = {
    "bgmi": {
        "name": "BGMI",
        "context": (
            "four-player Battle Royale squad tactics, compound holds, and shrinking rotations"
        ),
        "drill_focus": (
            "3-minute gyro spray transfer and smoke-cover revive execution in training grounds"
        ),
        "scenario_setup": (
            "Mid-game Zone 4 closing across an open ridge with two intact vehicles "
            "and limited smoke grenades."
        ),
        "unverified_claim": (
            "Seasonal weapon recoil tuning requires verification against active BGMI patch notes."
        ),
    },
    "free-fire": {
        "name": "Free Fire India",
        "context": ("50-player Battle Royale pacing and Clash Squad 4v4 economy and positioning"),
        "drill_focus": (
            "rapid cover placement timing, crosshair reset bursts, and squad push spacing"
        ),
        "scenario_setup": (
            "Clash Squad Round 4 with tight credits where two teammates must win an "
            "entry duel before rotating."
        ),
        "unverified_claim": (
            "Active character cooldown timers and weapon damage depend on the live OB patch."
        ),
    },
    "valorant": {
        "name": "VALORANT",
        "context": (
            "5v5 round-based Spike attack and defense with Agent roles and economy discipline"
        ),
        "drill_focus": (
            "head-level crosshair placement, counter-strafe bursts, and post-plant crossfires"
        ),
        "scenario_setup": (
            "Attacker Spike plant in a 3v3 post-plant retake with one Controller smoke "
            "and limited defender utility."
        ),
        "unverified_claim": (
            "Episode/Act rifle price and Agent ability charges require live patch verification."
        ),
    },
}


def _theme(game_id: str) -> dict[str, Any]:
    return _GAME_THEMES.get(
        game_id,
        {
            "name": game_id.upper(),
            "context": "competitive team coordination, mechanics mastery, and decision discipline",
            "drill_focus": "deliberate mechanical repetition and structured post-round review",
            "scenario_setup": (
                "High-pressure mid-round decision under limited information and timer pressure."
            ),
            "unverified_claim": (
                "Live competitive patch balance numbers await Domain Reviewer verification."
            ),
        },
    )


def _build_plan_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    defaults = payload.get("pack_defaults", {})
    mod_count = int(defaults.get("module_count", 4))
    lpm = int(defaults.get("lessons_per_module", 3))
    target_video = float(defaults.get("target_video_minutes", 3.5))
    topic = str(payload.get("input", {}).get("topic", "Competitive Fundamentals"))
    skill = str(payload.get("input", {}).get("skill_level", "intermediate"))
    game_name = str(payload.get("game_name", "Game"))
    duration = max(15, min(3000, mod_count * lpm * 25))
    return {
        "duration_minutes": duration,
        "module_count": mod_count,
        "lessons_per_module": lpm,
        "formats": ["text", "video", "slides", "handout", "diagram"],
        "assessment_types": ["multiple_choice", "short_answer", "assignment"],
        "media_plan": {
            "videos_per_lesson": 1,
            "target_video_minutes": target_video,
            "slide_deck_per_module": True,
            "handout_per_lesson": True,
        },
        "rationale": (
            f"Structured a {mod_count}-module {game_name} course on {topic} for {skill} "
            f"learners with {lpm} lessons per module, tactical diagrams, quizzes, and a rubric."
        ),
    }


def _build_curriculum_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    inp = payload.get("input", {})
    plan = payload.get("plan", {})
    module_specs = payload.get("module_specs", [])
    game = str(payload.get("game", "bgmi"))
    theme = _theme(game)
    topic = str(inp.get("topic", "Competitive Mastery"))
    audience = str(inp.get("target_audience", "Competitive esports learners"))
    skill = str(inp.get("skill_level", "intermediate")).title()
    region = str(inp.get("region", "India"))
    raw_objectives: list[str] = list(
        inp.get("learning_objectives", ["Execute core tactics cleanly"])
    )
    objectives = [{"id": f"obj-{i + 1}", "text": text} for i, text in enumerate(raw_objectives)]
    obj_ids = [o["id"] for o in objectives]
    duration = int(plan.get("duration_minutes", 180))

    modules_out: list[dict[str, Any]] = []
    pathway: list[dict[str, Any]] = []
    lesson_total = sum(len(m.get("lessons", [])) for m in module_specs) or 1
    per_lesson_mins = max(10, min(240, duration // lesson_total))

    stage_names = ["Foundation", "Execution", "Team Coordination", "Competitive Application"]
    for m_idx, m_spec in enumerate(module_specs):
        lessons_out: list[dict[str, Any]] = []
        for l_idx, l_spec in enumerate(m_spec.get("lessons", [])):
            assigned_obj = obj_ids[(m_idx + l_idx) % len(obj_ids)]
            obj_slice = obj_ids if (m_idx == 0 and l_idx == 0) else [assigned_obj]
            lessons_out.append(
                {
                    "id": l_spec["id"],
                    "order": l_idx + 1,
                    "title": f"{theme['name']}: {topic} — Module {m_idx + 1}.{l_idx + 1}",
                    "topics": [
                        f"{theme['name']} principle {(l_idx % 3) + 1}",
                        f"{region} competitive discipline & decision cues",
                    ],
                    "objective_ids": obj_slice,
                    "estimated_minutes": per_lesson_mins,
                }
            )
        mod_id = m_spec["id"]
        modules_out.append(
            {
                "id": mod_id,
                "order": m_idx + 1,
                "title": (
                    f"Module {m_idx + 1}: "
                    f"{stage_names[m_idx % len(stage_names)]} in {theme['name']}"
                ),
                "summary": (
                    f"Builds {skill.lower()} mastery of {topic} through {theme['context']}."
                ),
                "lessons": lessons_out,
            }
        )
        pathway.append(
            {
                "stage": f"Stage {m_idx + 1}: {stage_names[m_idx % len(stage_names)]}",
                "summary": (
                    f"Applies {theme['name']} fundamentals to objective "
                    f"{(m_idx % len(obj_ids)) + 1}."
                ),
                "module_ids": [mod_id],
            }
        )

    return {
        "frame": {
            "title": f"{theme['name']} {skill}: {topic}",
            "description": (
                f"Structured {theme['name']} esports course tailored for {audience} ({region}), "
                f"covering {theme['context']}."
            ),
            "audience": audience,
            "prerequisites": [
                f"Basic familiarity with {theme['name']} controls and match flow",
                "Willingness to review personal match VODs and drill systematically",
            ],
            "objectives": objectives,
            "outcomes": [
                f"Apply {obj['text'].rstrip('.')} under match pressure" for obj in objectives
            ],
            "duration_minutes": max(15, min(3000, duration)),
            "pathway": pathway,
        },
        "modules": modules_out,
    }


def _build_lesson_response(call: FakeCall, registry: GamePackRegistry) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    game = str(payload.get("game", "bgmi"))
    theme = _theme(game)
    lesson_title = str(payload.get("lesson_title", f"{theme['name']} Core Lesson"))
    topics = payload.get("topics", ["Decision making"])
    region = str(payload.get("region", "India"))
    minutes = int(payload.get("estimated_minutes", 20))

    pack = registry.get(game, include_disabled=True)
    verified_claims: list[dict[str, Any]] = []
    if pack is not None:
        for entry in pack.knowledge_base:
            if entry.status == "verified" and entry.can_verify_claims:
                fact_text = (
                    entry.fact[:240].rsplit(" ", 1)[0].rstrip(".,;:") + "."
                    if len(entry.fact) > 240
                    else entry.fact
                )
                verified_claims.append({"text": fact_text, "source_ids": [entry.id]})
                break

    claims = [
        *verified_claims,
        {"text": theme["unverified_claim"]},
    ]
    return {
        "title": lesson_title,
        "estimated_minutes": minutes,
        "explanation": (
            f"### {lesson_title}\n\n"
            f"This lesson develops repeatable habits for {theme['name']} in {region}, centering on "
            f"{', '.join(topics)} within {theme['context']}.\n\n"
            "Focus first on predictable spatial cues and team communication before attempting "
            "high-risk mechanical outplays."
        ),
        "examples": [
            {
                "title": f"{theme['name']} Match Sequence Example",
                "body": (
                    f"In competitive {theme['name']} rounds, structured pacing beats isolated "
                    "chases. Assign pre-engage timing so teammates reinforce angles immediately."
                ),
            }
        ],
        "tactical_breakdowns": [
            {
                "title": "Generic Layout Principle: Entry vs Anchor Spacing",
                "situation": (
                    "Two attackers contest an entrenched choke point on a generic symmetric sector "
                    "while the defending anchor controls crossfire cover."
                ),
                "steps": [
                    "Establish audio/visual reconnaissance before stepping into open angles.",
                    "Commit vision or disruptive utility strictly after teammate confirmation.",
                    "Maintain trade distance within 2 seconds of first contact.",
                ],
                "key_takeaway": (
                    "Tradeable spacing turns 50/50 duels into reliable team advantages."
                ),
            }
        ],
        "drills": [
            {
                "title": f"{theme['name']} Deliberate Practice Drill",
                "instructions": [
                    f"Warm up with {theme['drill_focus']}.",
                    "Record 5 reps and log clean execution vs rushed timing errors.",
                ],
                "duration_minutes": 10,
                "repetitions": 5,
                "success_criteria": "Complete 4 of 5 repetitions cleanly without breaking posture.",
            }
        ],
        "training_routines": [
            {
                "title": "Daily Match-Prep Block",
                "frequency": "4 sessions per week",
                "blocks": [
                    {"activity": f"{theme['name']} mechanics calibration", "minutes": 10},
                    {"activity": "Structured scrim VOD review", "minutes": 15},
                ],
            }
        ],
        "scenarios": [
            {
                "title": "Mid-Match Pressure Decision",
                "setup": theme["scenario_setup"],
                "decision_points": [
                    {
                        "prompt": "Commit utility immediately or hold for confirmed info?",
                        "recommended": (
                            "Confirm defender or opponent commitment with quick gather first."
                        ),
                        "reasoning": "Preserves resources for the decisive post-contact exchange.",
                    }
                ],
            }
        ],
        "claims": claims,
    }


def _build_mcq_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    game = str(payload.get("game", "bgmi"))
    theme = _theme(game)
    obj_text = str(payload.get("objective_text", "Apply core tactical spacing"))
    difficulty = str(payload.get("skill_level", "intermediate"))
    return {
        "difficulty": difficulty,
        "stem": (
            f"In {theme['name']}, which decision best supports the objective: '{obj_text}' "
            "when entering a contested sector?"
        ),
        "options": [
            {
                "id": "a",
                "text": (
                    "Coordinate utility timing and trade spacing with a teammate before peeking"
                ),
                "correct": True,
                "rationale": "Synchronized utility and trade distance maximize round conversion.",
            },
            {
                "id": "b",
                "text": "Sprint alone through an un-cleared sightline to look for an early duel",
                "correct": False,
                "rationale": "Isolated dry peeks forfeit trade potential and concede map control.",
            },
            {
                "id": "c",
                "text": "Spend all utility at round start before gathering opponent cues",
                "correct": False,
                "rationale": (
                    "Premature utility leaves the team vulnerable during the actual execute."
                ),
            },
            {
                "id": "d",
                "text": (
                    "Hold stationary angles indefinitely regardless of zone or objective timer"
                ),
                "correct": False,
                "rationale": (
                    "Passive play surrenders tempo and forces late, predictable rotations."
                ),
            },
        ],
        "explanation": (
            f"Strong {theme['name']} teams combine information gathering with coordinated "
            "utility and reliable teammate trade spacing rather than isolated dry peeks."
        ),
    }


def _build_short_answer_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    game = str(payload.get("game", "bgmi"))
    theme = _theme(game)
    obj_text = str(payload.get("objective_text", "Evaluate mid-round rotation decisions"))
    difficulty = str(payload.get("skill_level", "intermediate"))
    return {
        "difficulty": difficulty,
        "stem": (
            f"Describe two observable cues in {theme['name']} that tell your squad to pause an "
            f"engagement and reset positioning to satisfy '{obj_text}'."
        ),
        "model_answer": (
            f"Key reset cues in {theme['name']} include exhausted smoke/defensive utility and an "
            "unexpected multi-angle crossfire; disengaging preserves player numbers for a re-hit."
        ),
        "marking_points": [
            "Identifies resource depletion (missing cover or utility) as a reset trigger.",
            "Explains how preserving squad numbers protects end-game / objective win conditions.",
        ],
        "explanation": (
            "Knowing when not to force a disadvantaged fight is as critical as clean aim execution."
        ),
    }


def _build_assignment_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    game = str(payload.get("game", "bgmi"))
    theme = _theme(game)
    topic = str(payload.get("topic", "Competitive Play"))
    difficulty = str(payload.get("skill_level", "intermediate"))
    objectives = payload.get("objectives", [{"id": "obj-1", "text": "Core execution"}])
    obj_ids = [str(o["id"]) for o in objectives]
    return {
        "difficulty": difficulty,
        "title": f"{theme['name']} Match VOD & Tactical Reflection Assignment",
        "brief": (
            f"Review two recent {theme['name']} matches focused on {topic}. Annotate three key "
            "decision moments using generic schematic notes and document improvements for each."
        ),
        "deliverables": [
            "Timestamped three-decision match breakdown document",
            "Updated personal pre-match drill checklist",
        ],
        "rubric": {
            "levels": [
                {"id": "developing", "label": "Developing", "points": 1},
                {"id": "proficient", "label": "Proficient", "points": 3},
                {"id": "exemplary", "label": "Exemplary", "points": 5},
            ],
            "criteria": [
                {
                    "name": "Decision Identification & Cue Analysis",
                    "objective_ids": obj_ids[:1],
                    "descriptors": {
                        "developing": "Lists timestamps without clear spatial or timing cues.",
                        "proficient": "Identifies accurate cues and explains alternate plays.",
                        "exemplary": (
                            "Evaluates team-wide timing, economy, and communication tradeoffs."
                        ),
                    },
                },
                {
                    "name": "Actionable Drill Alignment",
                    "objective_ids": [obj_ids[-1]],
                    "descriptors": {
                        "developing": "Generic practice goal without measurable targets.",
                        "proficient": "Links error patterns to specific repeatable drills.",
                        "exemplary": (
                            "Defines measurable weekly drill KPIs tied directly to match mistakes."
                        ),
                    },
                },
            ],
        },
    }


def _note_snippet(instructions: Any, *, limit: int = 160) -> str:
    if not isinstance(instructions, str):
        return ""
    cleaned = " ".join(instructions.split()).strip()
    if not cleaned:
        return ""
    return cleaned[:limit]


def _build_course_refine_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    existing = payload.get("existing_course")
    if not isinstance(existing, dict) or not isinstance(existing.get("frame"), dict):
        return _build_curriculum_response(call)
    frame = deepcopy(existing["frame"])
    modules = deepcopy(existing.get("modules", []))
    note = _note_snippet(payload.get("instructions"))
    if note:
        desc = str(frame.get("description", "")).rstrip()
        frame["description"] = f"{desc} Refined focus: {note}."[:19000]
        if modules:
            summary = str(modules[0].get("summary", "")).rstrip()
            modules[0]["summary"] = f"{summary} ({note[:100]})"[:290]
    else:
        frame["description"] = f"{str(frame.get('description', '')).rstrip()} (Regenerated.)"[
            :19000
        ]
    return {"frame": frame, "modules": modules}


def _build_lesson_refine_response(call: FakeCall, registry: GamePackRegistry) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    existing = payload.get("existing_lesson")
    if not isinstance(existing, dict):
        return _build_lesson_response(call, registry)

    claims_out: list[dict[str, Any]] = []
    for raw_claim in existing.get("claims", []):
        if isinstance(raw_claim, dict) and isinstance(raw_claim.get("text"), str):
            entry: dict[str, Any] = {"text": raw_claim["text"]}
            source_ids = raw_claim.get("source_ids")
            if isinstance(source_ids, list) and source_ids:
                entry["source_ids"] = [str(s) for s in source_ids]
            claims_out.append(entry)
    if not claims_out:
        claims_out = [{"text": _theme(str(payload.get("game", "bgmi")))["unverified_claim"]}]

    note = _note_snippet(payload.get("instructions"))
    explanation = str(existing.get("explanation", "")).rstrip()
    if note:
        explanation = f"{explanation}\n\nRefined per instructions: {note}."[:19000]
    else:
        explanation = f"{explanation}\n\nRefined for clarity and drill pacing."[:19000]

    drills = deepcopy(existing.get("drills", []))
    if note and drills and isinstance(drills[0].get("instructions"), list):
        drills[0]["instructions"] = [
            *drills[0]["instructions"][:7],
            f"Refinement focus: {note[:140]}",
        ]

    return {
        "title": str(existing.get("title", payload.get("lesson_title", "Refined Lesson"))),
        "estimated_minutes": int(existing.get("estimated_minutes", 20)),
        "explanation": explanation,
        "examples": deepcopy(existing.get("examples", [])),
        "tactical_breakdowns": deepcopy(existing.get("tactical_breakdowns", [])),
        "drills": drills,
        "training_routines": deepcopy(existing.get("training_routines", [])),
        "scenarios": deepcopy(existing.get("scenarios", [])),
        "claims": claims_out,
    }


def _refine_item_text(existing: Any, *, instructions: Any, default: str) -> str:
    note = _note_snippet(instructions)
    if note:
        return f"{existing} (Refined: {note[:120]})" if existing else f"{default}: {note[:120]}"
    return f"{existing} (Refined)" if existing else default


def _build_mcq_refine_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    existing = payload.get("existing_item")
    if not isinstance(existing, dict) or not isinstance(existing.get("options"), list):
        return _build_mcq_response(call)
    note = payload.get("instructions")
    return {
        "difficulty": str(existing.get("difficulty", payload.get("skill_level", "intermediate"))),
        "stem": _refine_item_text(
            existing.get("stem"),
            instructions=note,
            default="Refined question",
        )[:980],
        "options": deepcopy(existing["options"]),
        "explanation": _refine_item_text(
            existing.get("explanation"),
            instructions=note,
            default="Refined explanation",
        )[:980],
    }


def _build_short_answer_refine_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    existing = payload.get("existing_item")
    if not isinstance(existing, dict) or not isinstance(existing.get("marking_points"), list):
        return _build_short_answer_response(call)
    note = payload.get("instructions")
    return {
        "difficulty": str(existing.get("difficulty", payload.get("skill_level", "intermediate"))),
        "stem": _refine_item_text(
            existing.get("stem"),
            instructions=note,
            default="Refined question",
        )[:980],
        "model_answer": str(existing.get("model_answer", "Explain key positioning triggers.")),
        "marking_points": list(existing["marking_points"]),
        "explanation": _refine_item_text(
            existing.get("explanation"),
            instructions=note,
            default="Refined explanation",
        )[:980],
    }


def _build_assignment_refine_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    existing = payload.get("existing_item")
    if not isinstance(existing, dict) or not isinstance(existing.get("rubric"), dict):
        return _build_assignment_response(call)
    note = payload.get("instructions")
    return {
        "difficulty": str(existing.get("difficulty", payload.get("skill_level", "intermediate"))),
        "title": str(existing.get("title", "Refined Assignment"))[:140],
        "brief": _refine_item_text(
            existing.get("brief"),
            instructions=note,
            default="Refined assignment brief",
        )[:1900],
        "deliverables": list(existing.get("deliverables", ["Refined tactical breakdown"])),
        "rubric": deepcopy(existing["rubric"]),
    }


def _build_media_scene_response(call: FakeCall) -> dict[str, Any]:
    payload = _extract_payload(call.user)
    lesson_title = str(payload.get("lesson_title", "Lesson")).strip() or "Lesson"
    instructions = str(payload.get("instructions") or "").strip()
    existing = payload.get("existing_scene")
    lex = str(payload.get("lexicon_sample") or payload.get("game_name") or "squad").strip()
    raw_segs = (
        existing.get("narration", {}).get("segments", [])
        if isinstance(existing, dict) and isinstance(existing.get("narration"), dict)
        else []
    )
    out_segs: list[dict[str, Any]] = []
    if raw_segs:
        for idx, seg in enumerate(raw_segs):
            if not isinstance(seg, dict):
                continue
            seg_text = str(seg.get("text", "")).strip() or f"Apply {lex} fundamentals."
            if idx == 0 and instructions:
                seg_text = f"{seg_text} {instructions}".strip()[:380]
            out_segs.append(
                {
                    "id": str(seg.get("id") or f"n{idx + 1}"),
                    "text": seg_text,
                    "pause_after_ms": int(seg.get("pause_after_ms", 250)),
                }
            )
    if not out_segs:
        base_text = f"Apply {lex} spacing discipline in {lesson_title}."
        updated_text = (
            f"{base_text} {instructions}".strip()[:380] if instructions else base_text[:380]
        )
        out_segs = [{"id": "n1", "text": updated_text, "pause_after_ms": 250}]
    purpose = (
        f"Updated scene guidance: {instructions}"[:190]
        if instructions
        else f"Clarify core execution steps for {lesson_title}."[:190]
    )
    return {
        "purpose": purpose,
        "narration": {"segments": out_segs},
        "visual": existing.get("visual", {}) if isinstance(existing, dict) else {},
    }


def install_fake_responders(
    client: FakeModelClient, game_packs: GamePackRegistry
) -> FakeModelClient:
    """Register contract-valid, game-aware responders for Phase 3, 4 & 5 agent schema names."""
    client.respond("course_plan", _build_plan_response)
    client.respond("course_curriculum", _build_curriculum_response)
    client.respond("lesson_content", lambda call: _build_lesson_response(call, game_packs))
    client.respond("quiz_mcq", _build_mcq_response)
    client.respond("quiz_short_answer", _build_short_answer_response)
    client.respond("assessment_assignment", _build_assignment_response)
    client.respond("course_refine", _build_course_refine_response)
    client.respond("lesson_refine", lambda call: _build_lesson_refine_response(call, game_packs))
    client.respond("quiz_mcq_refine", _build_mcq_refine_response)
    client.respond("quiz_short_answer_refine", _build_short_answer_refine_response)
    client.respond("assessment_assignment_refine", _build_assignment_refine_response)
    client.respond("media_scene", _build_media_scene_response)
    return client
