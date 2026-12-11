"""Self-contained schemas for Phase 3 agents and engine steps (ADR 0004, ADR 0010)."""

from __future__ import annotations

from typing import Any

from onebe_api.engine import SchemaRegistry

ORCHESTRATOR_BRIEF_SCHEMA = "orchestrator-brief.schema.json"
RESEARCH_BRIEF_SCHEMA = "research-brief.schema.json"

_SHORT_TEXT: dict[str, Any] = {
    "type": "string",
    "minLength": 1,
    "maxLength": 300,
    "pattern": r"\S",
}
_LONG_TEXT: dict[str, Any] = {
    "type": "string",
    "minLength": 1,
    "maxLength": 20000,
    "pattern": r"\S",
}
_NON_BLANK: dict[str, Any] = {"type": "string", "minLength": 1, "pattern": r"\S"}
_ENTITY_ID: dict[str, Any] = {
    "type": "string",
    "pattern": r"^[a-z]{2,5}_[0-9A-HJKMNP-TV-Z]{26}$",
}
_OBJECTIVE_ID: dict[str, Any] = {
    "type": "string",
    "pattern": r"^obj-[1-9][0-9]?$",
}

ORCHESTRATOR_BRIEF_JSON_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Orchestrator run brief",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "course_id",
        "game",
        "game_name",
        "game_patch_version",
        "run_kind",
        "input",
        "pack_defaults",
    ],
    "properties": {
        "course_id": _ENTITY_ID,
        "game": {"type": "string", "minLength": 1, "maxLength": 40, "pattern": r"\S"},
        "game_name": _SHORT_TEXT,
        "game_patch_version": {"type": "string", "minLength": 1, "maxLength": 40, "pattern": r"\S"},
        "run_kind": {"type": "string", "enum": ["plan", "full", "regeneration"]},
        "input": {"type": "object"},
        "pack_defaults": {
            "type": "object",
            "additionalProperties": False,
            "required": ["module_count", "lessons_per_module", "target_video_minutes"],
            "properties": {
                "module_count": {"type": "integer", "minimum": 1, "maximum": 20},
                "lessons_per_module": {"type": "integer", "minimum": 1, "maximum": 12},
                "target_video_minutes": {"type": "number", "minimum": 2, "maximum": 5},
            },
        },
        "plan": {"type": ["object", "null"]},
        "module_specs": {"type": "array", "items": {"type": "object"}},
    },
}

RESEARCH_BRIEF_JSON_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Research brief",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "game",
        "patch_version",
        "trademark_notice",
        "verified_entries",
        "unverified_entries",
        "verified_source_ids",
        "real_maps",
        "real_locations",
    ],
    "properties": {
        "game": {"type": "string", "minLength": 1, "maxLength": 40, "pattern": r"\S"},
        "patch_version": {"type": "string", "minLength": 1, "maxLength": 40, "pattern": r"\S"},
        "trademark_notice": _SHORT_TEXT,
        "verified_entries": {"type": "array", "items": {"type": "object"}},
        "unverified_entries": {"type": "array", "items": {"type": "object"}},
        "verified_source_ids": {"type": "array", "items": {"type": "string"}},
        "real_maps": {"type": "array", "items": {"type": "string"}},
        "real_locations": {"type": "array", "items": {"type": "string"}},
    },
}


def build_phase3_schemas() -> SchemaRegistry:
    """Contract schemas plus internal step-brief schemas used by the Phase 3 DAG."""
    registry = SchemaRegistry.with_contracts()
    registry.register(ORCHESTRATOR_BRIEF_SCHEMA, ORCHESTRATOR_BRIEF_JSON_SCHEMA)
    registry.register(RESEARCH_BRIEF_SCHEMA, RESEARCH_BRIEF_JSON_SCHEMA)
    return registry


def llm_plan_schema() -> dict[str, Any]:
    """Self-contained JSON Schema sent to the model client for InstructionalDesign."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "duration_minutes",
            "module_count",
            "lessons_per_module",
            "formats",
            "assessment_types",
            "media_plan",
            "rationale",
        ],
        "properties": {
            "duration_minutes": {"type": "integer", "minimum": 15, "maximum": 3000},
            "module_count": {"type": "integer", "minimum": 1, "maximum": 20},
            "lessons_per_module": {"type": "integer", "minimum": 1, "maximum": 12},
            "formats": {
                "type": "array",
                "minItems": 4,
                "maxItems": 6,
                "items": {
                    "type": "string",
                    "enum": ["text", "video", "slides", "handout", "diagram", "infographic"],
                },
            },
            "assessment_types": {
                "type": "array",
                "minItems": 1,
                "maxItems": 5,
                "items": {
                    "type": "string",
                    "enum": [
                        "multiple_choice",
                        "multiple_select",
                        "true_false",
                        "short_answer",
                        "assignment",
                    ],
                },
            },
            "media_plan": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "videos_per_lesson",
                    "target_video_minutes",
                    "slide_deck_per_module",
                    "handout_per_lesson",
                ],
                "properties": {
                    "videos_per_lesson": {"type": "integer", "enum": [1]},
                    "target_video_minutes": {"type": "number", "minimum": 2, "maximum": 5},
                    "slide_deck_per_module": {"type": "boolean", "enum": [True]},
                    "handout_per_lesson": {"type": "boolean", "enum": [True]},
                },
            },
            "rationale": {"type": "string", "minLength": 10, "maxLength": 2000, "pattern": r"\S"},
        },
    }


def llm_curriculum_schema(
    module_count: int, lessons_per_module: int | None = None
) -> dict[str, Any]:
    """Self-contained JSON Schema enforcing the designer-approved module & lesson counts."""
    lessons_count_bounds: dict[str, Any] = (
        {"minItems": lessons_per_module, "maxItems": lessons_per_module}
        if lessons_per_module is not None
        else {"minItems": 1, "maxItems": 20}
    )
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["frame", "modules"],
        "properties": {
            "frame": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "title",
                    "description",
                    "audience",
                    "prerequisites",
                    "objectives",
                    "outcomes",
                    "duration_minutes",
                    "pathway",
                ],
                "properties": {
                    "title": {"type": "string", "minLength": 3, "maxLength": 140, "pattern": r"\S"},
                    "description": _LONG_TEXT,
                    "audience": _SHORT_TEXT,
                    "prerequisites": {"type": "array", "maxItems": 20, "items": _SHORT_TEXT},
                    "objectives": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 8,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["id", "text"],
                            "properties": {
                                "id": _OBJECTIVE_ID,
                                "text": _SHORT_TEXT,
                            },
                        },
                    },
                    "outcomes": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": _SHORT_TEXT,
                    },
                    "duration_minutes": {"type": "integer", "minimum": 15, "maximum": 3000},
                    "pathway": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["stage", "summary", "module_ids"],
                            "properties": {
                                "stage": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 100,
                                    "pattern": r"\S",
                                },
                                "summary": _SHORT_TEXT,
                                "module_ids": {
                                    "type": "array",
                                    "minItems": 1,
                                    "items": _ENTITY_ID,
                                },
                            },
                        },
                    },
                },
            },
            "modules": {
                "type": "array",
                "minItems": module_count,
                "maxItems": module_count,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "order", "title", "summary", "lessons"],
                    "properties": {
                        "id": _ENTITY_ID,
                        "order": {"type": "integer", "minimum": 1},
                        "title": {
                            "type": "string",
                            "minLength": 3,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "summary": _SHORT_TEXT,
                        "lessons": {
                            "type": "array",
                            **lessons_count_bounds,
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "required": [
                                    "id",
                                    "order",
                                    "title",
                                    "topics",
                                    "objective_ids",
                                    "estimated_minutes",
                                ],
                                "properties": {
                                    "id": _ENTITY_ID,
                                    "order": {"type": "integer", "minimum": 1},
                                    "title": {
                                        "type": "string",
                                        "minLength": 3,
                                        "maxLength": 140,
                                        "pattern": r"\S",
                                    },
                                    "topics": {
                                        "type": "array",
                                        "minItems": 1,
                                        "maxItems": 12,
                                        "items": {
                                            "type": "string",
                                            "minLength": 1,
                                            "maxLength": 140,
                                            "pattern": r"\S",
                                        },
                                    },
                                    "objective_ids": {
                                        "type": "array",
                                        "minItems": 1,
                                        "items": _OBJECTIVE_ID,
                                    },
                                    "estimated_minutes": {
                                        "type": "integer",
                                        "minimum": 1,
                                        "maximum": 240,
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }


def llm_lesson_schema() -> dict[str, Any]:
    """Self-contained JSON Schema sent to the model client for ContentAgent."""
    proposed_claim: dict[str, Any] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["text"],
        "properties": {
            "text": _SHORT_TEXT,
            "source_ids": {
                "type": "array",
                "items": {"type": "string", "minLength": 1, "maxLength": 80, "pattern": r"\S"},
            },
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "title",
            "estimated_minutes",
            "explanation",
            "examples",
            "tactical_breakdowns",
            "drills",
            "training_routines",
            "scenarios",
            "claims",
        ],
        "properties": {
            "title": {"type": "string", "minLength": 3, "maxLength": 140, "pattern": r"\S"},
            "estimated_minutes": {"type": "integer", "minimum": 1, "maximum": 240},
            "explanation": _LONG_TEXT,
            "examples": {
                "type": "array",
                "minItems": 1,
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "body"],
                    "properties": {
                        "title": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "body": _LONG_TEXT,
                    },
                },
            },
            "tactical_breakdowns": {
                "type": "array",
                "minItems": 1,
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "situation", "steps", "key_takeaway"],
                    "properties": {
                        "title": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "situation": _LONG_TEXT,
                        "steps": {
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 15,
                            "items": _SHORT_TEXT,
                        },
                        "key_takeaway": _SHORT_TEXT,
                    },
                },
            },
            "drills": {
                "type": "array",
                "minItems": 1,
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "instructions", "duration_minutes", "success_criteria"],
                    "properties": {
                        "title": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "instructions": {
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 15,
                            "items": _SHORT_TEXT,
                        },
                        "duration_minutes": {"type": "integer", "minimum": 1, "maximum": 180},
                        "repetitions": {"type": "integer", "minimum": 1, "maximum": 1000},
                        "success_criteria": _SHORT_TEXT,
                    },
                },
            },
            "training_routines": {
                "type": "array",
                "minItems": 1,
                "maxItems": 5,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "frequency", "blocks"],
                    "properties": {
                        "title": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "frequency": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 80,
                            "pattern": r"\S",
                        },
                        "blocks": {
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 12,
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "required": ["activity", "minutes"],
                                "properties": {
                                    "activity": _SHORT_TEXT,
                                    "minutes": {"type": "integer", "minimum": 1, "maximum": 240},
                                },
                            },
                        },
                    },
                },
            },
            "scenarios": {
                "type": "array",
                "minItems": 1,
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "setup", "decision_points"],
                    "properties": {
                        "title": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 140,
                            "pattern": r"\S",
                        },
                        "setup": _LONG_TEXT,
                        "decision_points": {
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 8,
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "required": ["prompt", "recommended", "reasoning"],
                                "properties": {
                                    "prompt": _SHORT_TEXT,
                                    "recommended": _SHORT_TEXT,
                                    "reasoning": _SHORT_TEXT,
                                },
                            },
                        },
                    },
                },
            },
            "claims": {"type": "array", "minItems": 1, "items": proposed_claim},
        },
    }


def llm_mcq_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["difficulty", "stem", "options", "explanation"],
        "properties": {
            "difficulty": {
                "type": "string",
                "enum": ["beginner", "intermediate", "advanced", "pro"],
            },
            "stem": _LONG_TEXT,
            "options": {
                "type": "array",
                "minItems": 4,
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "text", "correct", "rationale"],
                    "properties": {
                        "id": {"type": "string", "pattern": r"^[a-h]$"},
                        "text": _SHORT_TEXT,
                        "correct": {"type": "boolean"},
                        "rationale": _SHORT_TEXT,
                    },
                },
            },
            "explanation": _LONG_TEXT,
        },
    }


def llm_short_answer_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["difficulty", "stem", "model_answer", "marking_points", "explanation"],
        "properties": {
            "difficulty": {
                "type": "string",
                "enum": ["beginner", "intermediate", "advanced", "pro"],
            },
            "stem": _LONG_TEXT,
            "model_answer": _LONG_TEXT,
            "marking_points": {"type": "array", "minItems": 2, "maxItems": 6, "items": _SHORT_TEXT},
            "explanation": _LONG_TEXT,
        },
    }


def llm_assignment_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["difficulty", "title", "brief", "deliverables", "rubric"],
        "properties": {
            "difficulty": {
                "type": "string",
                "enum": ["beginner", "intermediate", "advanced", "pro"],
            },
            "title": {"type": "string", "minLength": 3, "maxLength": 140, "pattern": r"\S"},
            "brief": _LONG_TEXT,
            "deliverables": {"type": "array", "minItems": 1, "maxItems": 6, "items": _SHORT_TEXT},
            "rubric": {
                "type": "object",
                "additionalProperties": False,
                "required": ["levels", "criteria"],
                "properties": {
                    "levels": {
                        "type": "array",
                        "minItems": 3,
                        "maxItems": 4,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["id", "label", "points"],
                            "properties": {
                                "id": {"type": "string", "pattern": r"^[a-z0-9_]{1,20}$"},
                                "label": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 40,
                                    "pattern": r"\S",
                                },
                                "points": {"type": "integer", "minimum": 0, "maximum": 100},
                            },
                        },
                    },
                    "criteria": {
                        "type": "array",
                        "minItems": 2,
                        "maxItems": 6,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["name", "objective_ids", "descriptors"],
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 100,
                                    "pattern": r"\S",
                                },
                                "objective_ids": {
                                    "type": "array",
                                    "minItems": 1,
                                    "items": _OBJECTIVE_ID,
                                },
                                "descriptors": {
                                    "type": "object",
                                    "minProperties": 2,
                                    "additionalProperties": _SHORT_TEXT,
                                },
                            },
                        },
                    },
                },
            },
        },
    }
